"""Frozen predecessor migrations/evidence. This file is not execution evidence."""

import hashlib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PINS = {
    (
        'docs/acc01-iam-p01-h08-008-source-delta.json'
    ): (
        'aa905540b187f3303ef8a5b6aa3489af5160097cc3706f0fba6aab168ffc4a63'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-008/packages/persistence/src/e'
        'aag_persistence/iam_authorization_envelope.py'
    ): (
        'c0a45d38349196ed18eb3db2c896b3b78f482b034b634a3d42b23d18d4c27411'
    ),
    (
        'docs/acc01-iam-p01-h08-009-source-delta.json'
    ): (
        '3549a886304a6091c7019ce4202d2cf2cbfcc542b54c7a8c965638d3b4076bfc'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-009/deployments/local/acc01/mi'
        'grations/acc01_008_iam_p01_authorization_closure.sql'
    ): (
        '39a5600bd947f3848307a84e5b9b554de4a0c1494cbdb9651cd43effac63cbc1'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-009/scripts/iam_p01_authorizat'
        'ion_contracts.py'
    ): (
        '1ec199a8ed55a670e771f3b144c27f646d68358c56e1c26f0dbadc4b9c1a13b5'
    ),
    (
        'docs/acc01-iam-p01-h08-010-source-delta.json'
    ): (
        '91a485677bfdcddaf25a0bb3107228f8b034fc55d505d74ca490429f973b2cb3'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-010/scripts/iam_p01_authorizat'
        'ion_contracts.py'
    ): (
        '3b1125ff4e84a481efbb2515b07aef247df74cbf27f6c089a323b920a0e3ca7e'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-010/tests/identity/test_iam_p0'
        '1_h08_010.py'
    ): (
        '42d1c2b2a62dd3bd9b248f2eef32dd0aa55918b1168acbb325fa1ca51524edbf'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-010/tests/identity/test_iam_p0'
        '1_h08_constraint_contracts.py'
    ): (
        '3a36e1e0edc367985e8baa34cb3beed2495ee1a53ee1a9493b62ff45ea0526f2'
    ),
    (
        'docs/acc01-iam-p01-h08-011-source-delta.json'
    ): (
        'db9c96335b7061a66af9bba1df6bb40590eea87d8fb6724bd2542947d4b48666'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-011/scripts/iam-p01-isolated-o'
        'wner.ps1'
    ): (
        '0e1ec9b0f52b2ac2c13cb018dc02ab618443b7e31f11b164816e5fd8a57bca7a'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-011/scripts/iam-p01-h08-owner.'
        'ps1'
    ): (
        '9ef2d97b0ca0baee29fc55004a02685eb9de0b29aa0e62b5643f080c0cf6bbf1'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-011/scripts/iam_p01_permission'
        '_successor.py'
    ): (
        '641eaf689d9981bbb2faeedc08e745dfb174781b4425a5302c8f78dec0c4e59a'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-011/tests/identity/test_iam_p0'
        '1_h08_010.py'
    ): (
        '28a4ee1ae54b28292fd8cb7059f99ae08f5a4a9f8aa152f285f77de33b9eccfc'
    ),
    (
        'docs/acc01-iam-p01-h08-012-source-delta.json'
    ): (
        '754e78fda7b7372a9f380fbbc6c17d70fd727f00b9819b749d114446b1e23a15'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-012/scripts/iam-p01-isolated-o'
        'wner.ps1'
    ): (
        'bfcb1b81b9ec5c861218e089309e475bc059ed16ed74b82603d509b351b8447f'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-012/scripts/iam-p01-h08-owner.'
        'ps1'
    ): (
        'eea4f5d875b0d225273876eac1cc4351ca30a021364498acb7d4fd0f5ce2008a'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-012/scripts/iam-p01-output-con'
        'tract.ps1'
    ): (
        '82f1149a266c2ab3662899ebca8ed2d07a09b9e0e7d03e9beb35baf6fc533747'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-012/scripts/iam_p01_permission'
        '_successor.py'
    ): (
        '3fcccde277bb11e7cc1bc498d8583542b7d4ffe63502bfde2ae6417856705294'
    ),
    (
        'docs/acc01-iam-p01-h08-013-source-delta.json'
    ): (
        '8a0e3f488ffa13c1eff6d43e2de5ba9e4b5a08eef06d8f5d2896b8fe92324825'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-014/scripts/iam_p01_postgresql'
        '_validation.py'
    ): (
        'f115777f0533dd447653838511e41f2b0cc651f9acebed1bbeb7ddfc816953ef'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-014/scripts/iam_p01_permission'
        '_successor.py'
    ): (
        'dd3f442ea5c374b45c64c2cb729511ca3abcf2e898dd97919f42e7fafc1671ba'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-014/scripts/iam_p01_isolated_o'
        'wner.py'
    ): (
        '06b627ec616f0bdc0cd42be2bd31a3f9a1819f6ea53681a08c7d5c752c3be776'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-014/scripts/acc01-iam-p01-owne'
        'r-validation.ps1'
    ): (
        '85f76f6901b40c8c4a1aa037469abf8987ff41d3e845be83e2a0e1925ff86bc6'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-014/tests/identity/test_iam_p0'
        '1_h08.py'
    ): (
        'dcec40f06393c62d75e6969ee4db9d71ca8e55596e6466ca08e4a6265aea7ef4'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-014/tests/identity/test_iam_p0'
        '1_preservation.py'
    ): (
        'fd4bc7c4dc8a5259562dc428e90584326790a533eeb05ef89b63beeb25cb7c89'
    ),
    (
        'docs/acc01-iam-p01-h08-014-source-delta.json'
    ): (
        '86fe0bad6a18e2756d4125712fd556a27ef92d5aae02d9ade419e25000f090d2'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-015/deployments/local/acc01/ia'
        'm-p01-authorization-sources.json'
    ): (
        'ae9e59e3914e2bc645a5672e8e17302c058bfbc165f72b2ddce94e87bb1c738a'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-015/deployments/local/acc01/mi'
        'gration-sources.json'
    ): (
        'fca02b6714c93a5025e288d7a0926f098a84e76f177440b3a994a72600e721c2'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-015/deployments/local/acc01/mi'
        'grations/acc01_008_iam_p01_authorization_closure.sql'
    ): (
        '11f324eb5d6039e209db05089ded447a2198bd2c4793275c1425f56414e92160'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-015/packages/persistence/src/e'
        'aag_persistence/repositories.py'
    ): (
        '4d8e5df0279c73ad1a67f6cd1bba3e18cbd3697045cf87d54da1951ba6ec76e2'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-015/scripts/acc01-iam-p01-owne'
        'r-validation.ps1'
    ): (
        'c9a9f13a34ec7dd0275213e89fff26594502f4baa152905280e89c5d73c637e1'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-015/scripts/iam_p01_authorizat'
        'ion_contracts.py'
    ): (
        'b0c77958839b0183e8c271c715b059e5a0ed99198790ec474321137f54d16f79'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-015/scripts/iam_p01_isolated_o'
        'wner.py'
    ): (
        '5cb62a67bb3e2b70ba887874a3364d5ff555e0d78661a94a852ae334845a656d'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-015/scripts/iam_p01_permission'
        '_successor.py'
    ): (
        'e3c0e522d40018d4e3317c8fbee3a2ce26b624c3d9168563754a8e42e928da37'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-015/scripts/iam_p01_pg_diagnos'
        'tics.py'
    ): (
        '11701f8d145d290039a21b2f760b9892f9e2fd7386b03d2932b2bfd90b016246'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-015/tests/identity/test_iam_p0'
        '1_h08.py'
    ): (
        'f9d211f91b777072c923dc5dff1b0b1d95558df1f3acc5420d1c5d472ac55cfe'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-015/tests/identity/test_iam_p0'
        '1_preservation.py'
    ): (
        'ddea93e86bbf480d09a2a4eefa3ca2354e69bfa8b2cd2c035274b090c4971cac'
    ),
    (
        'deployments/local/acc01/migrations/acc01_008_iam_p01_authorizati'
        'on_closure.sql'
    ): (
        '75dc104f0e7c790b16962affc503b55958f7b51c133e26b182868a3d3a7e400f'
    ),
    (
        'docs/acc01-iam-p01-h08-diagnostic-sources.json'
    ): (
        '8155ab0812e31c46b4cbe1edc12a2b2f9f929a717ff58a786b80618d16a36990'
    ),
    (
        'docs/acc01-iam-p01-h08-diagnostic-sources-v2.json'
    ): (
        '516d62b133b1fddd5af15db1708946ee8a658e41169ee6227ddf19b6350259bb'
    ),
    (
        'scripts/iam_p01_h08_permission_inspect.py'
    ): (
        '87aab93e24ef5b7b7e3e71f9eafedc65ef3958cf869de5e9d2569ec272996b13'
    ),
    (
        'docs/acc01-iam-p01-h08-007-source-delta.json'
    ): (
        '558bb24f61e5c0bcad1a8e4c1ba4f95bde3fb4569c85fcf98e59abcdb53fca6d'
    ),
    (
        'deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.'
        'sql'
    ): (
        '62eb5dc2be0b02fa2c17438c54625f7004de94814e56d451774934afb38407f1'
    ),
    (
        'deployments/local/acc01/migrations/acc01_007_iam_p01_permission_'
        'boundary.sql'
    ): (
        '40bd174620eb59f9ccb6a4c19da973758734d4b1de78bbbfaaf7b90fbdfb8ceb'
    ),
    (
        'docs/acc01-iam-p01-h07-source-delta.json'
    ): (
        '08058073b98d2afc3c5e1570ad8dd471a74b6b1755e481d8e1168a0a8ca69fd6'
    ),
    (
        'docs/acc01-iam-p01-h06-source-delta.json'
    ): (
        'fd3040cc4884524212366938b535367d32820af327013f68380eec9787b549d6'
    ),
    (
        'docs/acc01-iam-p01-h05-source-delta.json'
    ): (
        'c17b704071f2a41d4abcfe97df914617c830a0f8cfb0cb7f3d32fd04efc49d2e'
    ),
    (
        'docs/acc01-org-source-delta.json'
    ): (
        'c24886b1e34213353d63ffe217cd937219de9deeef1d6156cc45070bcb019b64'
    ),
    (
        'deployments/local/acc01/migrations/acc01_003_organization_hierar'
        'chy.sql'
    ): (
        'd8c806ecb421fe877709e242ed689cb86efbab91e1e71a9a4d19ebe2afc44067'
    ),
    (
        'deployments/local/acc01/migrations/acc01_004_workspace_initial_a'
        'dministration.sql'
    ): (
        '4afb9f94420222ef43a3ffbb463119f0905f5707416b785d54809c98672325e0'
    ),
    (
        'deployments/local/acc01/migrations/acc01_005_principal_discovery'
        '.sql'
    ): (
        'dfdd012e1865268636c2f039c3db3ec811c1a91ddb44ead2bac0281812ce776d'
    ),
    (
        'docs/acc01-iam-p01-h08-015-source-delta.json'
    ): (
        'f39cd291318d6214317d698a96b8ea9132cb3557764acae66f3cf4ce5d8cfa4b'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-016/deployments/local/acc01/iam-p01-authorization-sources.json'
    ): (
        '2cfe3c75dd9e5d95b030fd42deed954a6839b5598f7b9ae496560708a2d09607'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-016/deployments/local/acc01/migration-sources.json'
    ): (
        '64753035462401b9e869d59a9f5d51dd5d0a69f2f41b623f578f1730492c6dda'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-016/deployments/local/acc01/migrations/acc01_008_iam_p01_authorization_closure.sql'
    ): (
        'bce0cb15208dc4ad4676c93544d07a2f761aaec0f65416cf2a6d19cb692feff9'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-016/docs/13-development/open-issues-and-validation.md'
    ): (
        'd703325155b3f0da20a257735b6d5115b205b1844a60753f2c7fd4eeb4af296e'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-016/packages/persistence/src/eaag_persistence/acc01_diagnostics.py'
    ): (
        'f4ab3feab23caee37c8a2ed44b588ba17176aaf3ac66d1078d9256e8409e3fb3'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-016/packages/persistence/src/eaag_persistence/iam_authorization_envelope.py'
    ): (
        '2bafa9af63aba7e9906c582140c1fc9132c3b5d5572e70a3cf3a71ea4118b0b3'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-016/packages/persistence/src/eaag_persistence/repositories.py'
    ): (
        '1c95af4e76fc405b0f5b8798925c76c38d111d38fa7f17948d56ae08e5a477d5'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-016/scripts/acc01-iam-p01-owner-validation.ps1'
    ): (
        'f1fa5ac3757a564d745a44540f914c8356c8739c032461449ed583b1876607dc'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-016/scripts/iam-p01-h08-owner.ps1'
    ): (
        '22b3a3e5d239980e84ba35dcd1b8a36d3eea667b1ee75485cb5f27d1443c4c50'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-016/scripts/iam-p01-isolated-owner.ps1'
    ): (
        'e07e9d8d7fb1f3c7cb3a0d96189880d2638a6b70f8d33cf22f272ee6f26c9520'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-016/scripts/iam-p01-output-contract.ps1'
    ): (
        'b78ea90622bc987d9757024fc07a499494e4131dfa19eb87785bc2f7cee0c52e'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-016/scripts/iam_p01_authorization_contracts.py'
    ): (
        '11bdc7f9180abc4ccadbecafa8e6d2e9b7640e4f76deeb969eedf29ed09cd11d'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-016/scripts/iam_p01_isolated_owner.py'
    ): (
        '387b2e1378f0024ee31f3b24774ca20bb57746fc44cee2cf1affcdb53c69ab96'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-016/scripts/iam_p01_permission_successor.py'
    ): (
        '45130f04a939677e29d1076554f0af50e92b4953fcec642b5f2726ebbb805d86'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-016/scripts/iam_p01_pg_diagnostics.py'
    ): (
        '385f631213fdeb49de9e1d71992f54607adce65a2f098eee6d1cb00919e1eb66'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-016/scripts/iam_p01_postgresql_validation.py'
    ): (
        '9fb6bd693df0e3d9b5774c5ea920c25f908803818dde789ddb099772d392dfb5'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-016/scripts/iam_p01_preparation.py'
    ): (
        '063c341a7c9fe31fadabbacc15cbd1b6bf1b3713ed7fc58e42469e2666b155bb'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-016/tests/identity/test_iam_p01_h08.py'
    ): (
        'd3b1e0f1eeb475e6413213f932b8cb512594782a2939bb5116a681103df94e7a'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-016/tests/identity/test_iam_p01_preservation.py'
    ): (
        '9160d77fbb539e7f6913c59a9fe26ac6c1b3b0b0dcaaa30b52d10c73beddf474'
    ),
    (
        'docs/acc01-iam-p01-h08-016-source-delta.json'
    ): (
        'c8398d088d11328273653157d920e3683518d54617bf811c2e386743a321278f'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-017/docs/13-development/open-issues-and-validation.md'
    ): (
        '5ec7a3743c47fe2b6089830df4dfda1afcc551fe9e9726db3e59ed8dce39090e'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-017/scripts/acc01-iam-p01-owner-validation.ps1'
    ): (
        '35f3dc36f66e21f48d6b80fb5e410b18f3ef49ceb58f6e129435f9ecfcedc41d'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-017/scripts/iam-p01-browser-validation.mjs'
    ): (
        '6060d4ca5bb444dfb4d9afb2388e4501144abefcde7203c9b0894cc1800b74ac'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-017/scripts/iam-p01-isolated-owner.ps1'
    ): (
        '81c9409ee80c404f05dd008ecc01e88f2641179f0e6fc16f263b1340c09ce4b3'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-017/scripts/iam-p01-output-contract.ps1'
    ): (
        'b9eb9f8639d53ffc65a224af5844e60008b280e8a9ec4bd57603201cbab2225a'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-017/scripts/iam-p01-h08-targeted-owner.ps1'
    ): (
        'a3bda13b1ef8bbe19422fedea3d1b0181d64341681739d395d4df513c17cca1a'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-017/scripts/iam_p01_h08_live_harness.py'
    ): (
        '1dac40dc431849f22ba8f2dae29117fe2546cdac91dd75ca02373412a30e1929'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-017/scripts/iam_p01_isolated_owner.py'
    ): (
        'fcb05d96d356561596b3ac1bb6799da23cc94eca987f1c10772e645cd43b3a62'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-017/scripts/iam_p01_permission_successor.py'
    ): (
        'edb54995ddda0b99b20e9cb485b5420f4024c470548e5f4f2a2ed92198d3e33d'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-017/tests/identity/iam_p01_h08_016_targeted_owner_harness.ps1'
    ): (
        'c4c8db9230571bc90ce09cec37785d324c63905175cca641bf168df9a4c20810'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-017/tests/identity/test_iam_p01_h08.py'
    ): (
        '49b84f2fc878555d5a41a6a8a9c489d97f2ed744de18375c6cbe5e47216d054b'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-017/tests/identity/test_iam_p01_h08_016.py'
    ): (
        'c78bb08de14cf1f32bf5ebae02e03a285b0395afbac61fe3117c6ca5f9437055'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-017/tests/identity/test_iam_p01_preservation.py'
    ): (
        '39017cf9a5db0da1bb829439f1e7d5fad9195b49a27c5e1e0ddd6db76314fa9c'
    ),
    (
        'docs/acc01-iam-p01-h08-017-source-delta.json'
    ): (
        '118b03804b0614045acf913ef38ccc0eb8283364e5d806c507cf9fa854f86ef9'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-018/docs/13-development/open-issues-and-validation.md'
    ): (
        '9af04f68f00de0d17a3affae07a9e111bb7b76dfda75eb95ea35eff904ce0e0b'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-018/scripts/acc01-iam-p01-owner-validation.ps1'
    ): (
        '909b8b8217efc3454fd33b2bc1b0e03f6c2ef9c56f0ed2c1e03dcede69fb6049'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-018/scripts/iam-p01-browser-validation.mjs'
    ): (
        '6fc0877eb4e57c726936f8bd3af209f692db2d8d7edc1e061db0206362e0579f'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-018/scripts/iam-p01-h08-owner.ps1'
    ): (
        'a2d01cb2d701e2db8f9ce6e55995c13c44bb36bb0792dd1836fb77952ae8325c'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-018/scripts/iam-p01-h08-targeted-owner.ps1'
    ): (
        '64537519aee4724fcbb25ac9ad1361c132f9d0fa231915999fc09e9466a86240'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-018/scripts/iam-p01-isolated-owner.ps1'
    ): (
        'b67a8250ff31bf7bdc36234fac0769580050735df0c63fa4a84d230410f8719c'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-018/scripts/iam-p01-output-contract.ps1'
    ): (
        '8ab5e8f555f114e3d5c9676d3aa9bf8528c8ee41a632f31c7fe0bb8ef8d85bce'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-018/scripts/iam_p01_h08_live_harness.py'
    ): (
        'cbef22478e48330bd5d9a9e05f5e247c6c6ecd436813d34cf410e21361508ef5'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-018/scripts/iam_p01_isolated_owner.py'
    ): (
        '4ba209346da838b9a6d7790fef125b9f011bb071c502e7dd550a371144704c2e'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-018/scripts/iam_p01_permission_successor.py'
    ): (
        'e898b3acd6c248c52f7634a9c52a22d5ceba59a38d6486f005559e4513a9e610'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-018/tests/identity/iam_p01_h08_016_targeted_owner_harness.ps1'
    ): (
        '99b081a5c96f79b4a1b90ab1d9f8fa0849de4f1e2951729e12fcf7a94c89571c'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-018/tests/identity/iam_p01_h08_017_browser_harness.ps1'
    ): (
        '275fe634a0a7158a5c9f1d28e3edc607be8a3471a583e3836f3073d2297a0ab3'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-018/tests/identity/test_iam_p01_h08.py'
    ): (
        'dbab1658a2fc1528f44142fe12293340a0b7bc285b7e5285ba52369e31e2abc7'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-018/tests/identity/test_iam_p01_h08_016.py'
    ): (
        '9137ec16301eae1d6c4df6752967eba9f625fd6fd8cecad97838b876ec2771c9'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-018/tests/identity/test_iam_p01_h08_017.py'
    ): (
        '1e806a979f66eed68016513f773ece04814fe20f1e85dba22af196029b756989'
    ),
    (
        'docs/source-snapshots/iam-p01-h08-018/tests/identity/test_iam_p01_preservation.py'
    ): (
        'ff40110410b4bfc38e63e00f92be20b168b83f45788601513cd523186d67de8f'
    ),
}


class P01Preservation(unittest.TestCase):
    def test_original_migration_and_manifest_bytes(self):
        for path, digest in PINS.items():
            with self.subTest(path=path):
                self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), digest)
