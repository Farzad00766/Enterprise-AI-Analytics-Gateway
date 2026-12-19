-- ACC-01 owning membership projection; no table access or role inheritance.
GRANT EXECUTE ON FUNCTION organization.acc01_membership(text,text,text)
TO eaag_s03_identity;
