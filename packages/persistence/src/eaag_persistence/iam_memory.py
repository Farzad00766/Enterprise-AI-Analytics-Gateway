"""P01 participant in the EXISTING MemoryManagementTransaction.

Identity state is consumed exclusively through its owning transaction ports.
No independent principal/session store, fallback, fixture or role assignment.
"""

from eaag_application.identity.directory import DirectoryPage, IdentitySummary
from eaag_application.identity.management import authority_action, scope_contract
from eaag_domain.audit import ActorResolution, AuditEvent, AuditResource, EventType, Outcome
from eaag_domain.errors import AuthorizationDenied, ConcurrencyConflict, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.identity import AccountStatus, IdentityPreferences, Principal
from eaag_domain.organizations import (
    MembershipStatus, OrganizationMembership, WorkspaceMembership,
)
from eaag_domain.policy import Effect
from eaag_domain.values import ConcurrencyVersion, PrincipalReference, PrincipalType


class MemoryIdentityManagementParticipant:
    def authorize(self, scope):
        decision = self.decide(authority_action("identity.list", scope), scope)
        if decision.effect is not Effect.ALLOW or decision.obligations or decision.composition is not None:
            self.deny(authority_action("identity.list", scope))
        return decision

    def visible_page(self, scope, query):
        self._active()
        # Defense in depth: direct adapter calls must not bypass the application PEP.
        decision = self.decide(authority_action("identity.list", scope), scope)
        if decision.effect is not Effect.ALLOW or decision.obligations or decision.composition is not None:
            raise AuthorizationDenied("Identity directory unavailable")
        values = []
        for account in self.idtx.principals():
            if account.reference.principal_type is not PrincipalType.HUMAN_USER:
                continue
            member = None
            if scope.kind == "organization":
                member = self.state.organization_members.get((scope.organization_id, account.reference.principal_id))
                if member is None:
                    continue
            # Scope eligibility precedes all filtering/counting/sorting/pagination.
            if query.identity_status is not None and account.status is not query.identity_status:
                continue
            if query.membership_status is not None and (member is None or member.status is not query.membership_status):
                continue
            if query.search.casefold() not in (
                account.reference.principal_id + "\n" + account.display_name.value
            ).casefold():
                continue
            values.append(IdentitySummary(
                account.reference, account.display_name, account.status, account.version,
                member.status if member else None, member.version if member else None,
            ))
        def key(item):
            primary = {
                "principalId": item.principal.principal_id,
                "displayName": item.display_name.value.casefold(),
                "identityStatus": item.identity_status.value,
            }[query.sort]
            return primary, item.principal.principal_id
        values.sort(key=key, reverse=query.descending)
        page = DirectoryPage(scope, tuple(values[query.offset:query.offset + query.limit]), len(values), query.offset, query.limit)
        self.iam_audit(authority_action("identity.list", scope), scope, "directory", kind="directory")
        self.commit()
        return page

    def _iam_target(self, scope, target):
        account = self.idtx.principal(target)
        if account is None or account.reference.principal_type is not PrincipalType.HUMAN_USER:
            raise AuthorizationDenied("Scoped identity unavailable")
        if scope.kind != "platform" and (scope.organization_id, target) not in self.state.organization_members:
            raise AuthorizationDenied("Scoped identity unavailable")
        if scope.kind == "workspace" and (scope.workspace_id, target) not in self.state.workspace_members:
            raise AuthorizationDenied("Scoped identity unavailable")
        return account

    def iam_membership_scopes(self, scope, target, query):
        account = self._iam_target(scope, target)
        member = self.state.organization_members[(scope.organization_id, target)]
        candidates = []
        if account.status is AccountStatus.ACTIVE and member.status is MembershipStatus.ACTIVE:
            for workspace in self.state.workspaces.values():
                if workspace.organization_id != scope.organization_id:
                    continue
                selected = Scope("workspace", scope.organization_id, workspace.workspace_id)
                decision = self.decide("workspace.membership.manage", selected)
                if decision.effect is not Effect.ALLOW or decision.obligations or decision.composition is not None:
                    continue
                if not self._effective_active(self.organization(scope), workspace):
                    continue
                # Management reach may disclose the selected scope ID, not
                # independently protected workspace metadata or data contents.
                readable = self.decide("workspace.read", selected)
                label = workspace.name.value if readable.effect is Effect.ALLOW and not readable.obligations and readable.composition is None else workspace.workspace_id.value
                if query.search.casefold() not in (workspace.workspace_id.value + "\n" + label).casefold():
                    continue
                candidates.append({"scope": scope_contract(selected), "label": label})
        candidates.sort(key=lambda item: item["scope"]["workspaceId"])
        return {"items": candidates[query.offset:query.offset + query.limit],
                "total": len(candidates), "offset": query.offset, "limit": query.limit}

    def iam_read(self, scope, target, kind):
        account = self._iam_target(scope, target)
        if kind == "identity.activity.read":
            return {"items": list(self.idtx.management_activity(
                scope, target, self.owner.tokens.digest(self.authentication),
            ))}
        if kind == "identity.sessions.read":
            credential = self.idtx.credential(target)
            def live(session):
                if credential is None:
                    return False
                try:
                    session.require_live(self.now, account, credential)
                    return True
                except AuthorizationDenied:
                    return False
            return {"items": [{
                "sessionId": session.context.session_id,
                "issuedAt": session.context.authenticated_at.isoformat(),
                "expiresAt": session.context.expires_at.isoformat(),
                "idleExpiresAt": session.idle_expires_at.isoformat(),
                "revoked": session.revoked,
                "version": 2 if session.revoked else 1,
                "live": live(session),
            } for session in self.idtx.sessions_for(target)]}
        if kind == "membership.read":
            result = []
            org_member = self.state.organization_members.get((scope.organization_id, target))
            if org_member is not None:
                result.append({"scope": scope_contract(Scope("organization", scope.organization_id)),
                               "status": org_member.status.value, "version": org_member.version.value})
            for (workspace_id, principal_id), member in self.state.workspace_members.items():
                if principal_id != target or member.organization_id != scope.organization_id:
                    continue
                candidate = Scope("workspace", scope.organization_id, workspace_id)
                if scope.kind == "workspace" and candidate != scope:
                    continue
                decision = self.decide("workspace.membership.manage", candidate)
                if decision.effect is not Effect.ALLOW or decision.obligations:
                    continue
                workspace = self.workspace(candidate)
                org = self.organization(candidate)
                result.append({
                    "scope": scope_contract(candidate), "status": member.status.value,
                    "version": member.version.value,
                    "effectiveEligible": member.status is MembershipStatus.ACTIVE
                        and org_member is not None and org_member.status is MembershipStatus.ACTIVE
                        and account.status is AccountStatus.ACTIVE
                        and self._effective_active(org, workspace),
                })
            return {"items": result}
        member = self.state.organization_members.get((scope.organization_id, target))
        return {
            "principalId": target, "displayName": account.display_name.value,
            "identityStatus": account.status.value, "version": account.version.value,
            "membershipStatus": member.status.value if member else None,
            "membershipVersion": member.version.value if member else None,
            "scope": scope_contract(scope),
            "preferences": {
                "locale": account.preferences.locale, "timezone": account.preferences.timezone.value,
            },
        }

    def _iam_coverage(self):
        """Current effective administrative permission coverage, under shared locks."""
        result = {}
        scopes = {assignment.scope for assignment in self.state.assignments}
        for scope in scopes:
            if scope.kind not in {"organization", "workspace"}:
                continue
            bundles = set()
            for account in self.idtx.principals():
                if account.status is not AccountStatus.ACTIVE or account.reference.principal_type is not PrincipalType.HUMAN_USER:
                    continue
                facts = self._facts_for(account.reference, scope)
                if not (facts.memberships_active and facts.organization_active and facts.workspace_active):
                    continue
                # Preserve each established administrative bundle on at least
                # one eligible human, not a union split over different people.
                covered = facts.candidates.permissions & {
                    "membership.manage", "role.manage", "workspace.membership.manage",
                    "organization.update", "organization.suspend", "organization.reactivate",
                    "workspace.create", "workspace.update", "workspace.suspend", "workspace.reactivate",
                }
                if covered:
                    bundles.add(frozenset(covered))
            result[scope] = bundles
        return result

    def iam_mutate(self, command, verifier):
        action, scope, target = command.action, command.scope, command.target
        self._active()
        decision = self.decide(authority_action(action, scope), scope)
        if decision.effect is not Effect.ALLOW or decision.obligations or decision.composition is not None:
            raise AuthorizationDenied("Identity mutation unavailable")
        admission_key = None
        if action == "membership.add":
            if scope.kind == "organization":
                admission_key = (
                    self.identity.principal.principal_id,
                    scope.organization_id.value,
                    target,
                )
                if self.state.admissions.get(admission_key) is not True:
                    raise AuthorizationDenied("Approved IAM subject admission required")
            else:
                decision = self.decide("membership.manage", Scope("organization", scope.organization_id))
                if decision.effect is not Effect.ALLOW or decision.obligations or decision.composition is not None:
                    raise AuthorizationDenied("Organization membership administration required")
        disruptive = action in {"identity.suspend", "membership.suspend", "membership.revoke"}
        if disruptive and target == self.identity.principal.principal_id:
            raise AuthorizationDenied("Self lockout is not supported")
        before = self._iam_coverage() if disruptive else {}
        if action == "identity.create":
            if self.idtx.principal(target) is not None:
                raise ConcurrencyConflict("Identity already exists")
            account = Principal(PrincipalReference(target, PrincipalType.HUMAN_USER),
                                command.display_name, AccountStatus.ACTIVE, ConcurrencyVersion(1),
                                command.preferences or IdentityPreferences())
            self.idtx.create_local(account, verifier)
            return 1
        if action.startswith("identity."):
            account = self._iam_target(scope, target)
            if action == "identity.sessions.revoke":
                session = next((s for s in self.idtx.sessions_for(target)
                                if s.context.session_id == command.session_id), None)
                if session is None:
                    raise AuthorizationDenied("Session unavailable")
                ConcurrencyVersion(2 if session.revoked else 1).require(command.expected)
                self.idtx.revoke_session_id(target, command.session_id)
                return 2
            if action == "identity.update":
                changed = account.edit_profile(
                    command.display_name, command.preferences or account.preferences, command.expected,
                )
            elif action == "identity.suspend":
                changed = account.disable(command.expected)
            elif action == "identity.reactivate":
                changed = account.reactivate(command.expected)
            else:
                raise InvalidValue("Unsupported identity mutation")
            self.idtx.save_principal(changed, command.expected.value)
            if action == "identity.suspend":
                self.idtx.revoke(target)
            version = changed.version.value
        else:
            account = self.idtx.principal(target)
            if account is None or account.reference.principal_type is not PrincipalType.HUMAN_USER:
                raise AuthorizationDenied("Membership subject unavailable")
            if action == "membership.add":
                account.require_active(human=True)
            if scope.kind == "workspace":
                parent = self.state.organization_members.get((scope.organization_id, target))
                if parent is None or parent.status is not MembershipStatus.ACTIVE:
                    raise AuthorizationDenied("Active organization membership required")
                workspace = self.workspace(scope)
                org = self.organization(scope)
                if workspace is None or not self._effective_active(org, workspace):
                    raise AuthorizationDenied("Effective workspace unavailable")
                records, key = self.state.workspace_members, (scope.workspace_id, target)
                new = lambda: WorkspaceMembership(scope.organization_id, scope.workspace_id, target,
                                                   MembershipStatus.ACTIVE, ConcurrencyVersion(1))
            else:
                records, key = self.state.organization_members, (scope.organization_id, target)
                new = lambda: OrganizationMembership(scope.organization_id, target,
                                                       MembershipStatus.ACTIVE, ConcurrencyVersion(1))
            current = records.get(key)
            if action == "membership.add":
                if current is not None:
                    raise ConcurrencyConflict("Membership already exists")
                changed = new()
            else:
                if current is None:
                    raise AuthorizationDenied("Membership unavailable")
                transition = {
                    "membership.suspend": current.suspend,
                    "membership.reactivate": current.reactivate,
                    "membership.revoke": current.revoke,
                }[action]
                changed = transition(command.expected)
            records[key] = changed
            if admission_key is not None:
                self.state.admissions[admission_key] = False
            version = changed.version.value
        if disruptive:
            after = self._iam_coverage()
            if any(
                not any(required <= remaining for remaining in after.get(scope, set()))
                for scope, bundles in before.items() for required in bundles
            ):
                raise AuthorizationDenied("Last effective administrative coverage cannot be removed")
        return version

    def id_management_receipt(self, operation_id):
        return self.idtx.management_receipt(self.identity.principal.principal_id, operation_id)

    def save_id_management_receipt(self, operation_id, receipt):
        self.idtx.save_management_receipt(self.identity.principal.principal_id, operation_id, receipt)

    def iam_audit(self, action, scope, resource_id, *, kind="principal"):
        from eaag_domain.audit.iam import iam_event_type, validate_iam_event

        self.event = AuditEvent(
            self.owner.tokens.identifier(),
            iam_event_type(action),
            self.now, scope, action, Outcome.SUCCEEDED, "iam-p01",
            self.request_id, self.request_id, "internal", ActorResolution.AUTHENTICATED,
            principal=self.identity.principal, resource=AuditResource(resource_id, kind),
        )
        validate_iam_event(self.event)
