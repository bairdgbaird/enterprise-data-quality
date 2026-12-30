-- Portable SQLite example. Import the six source CSVs into matching tables, then run the views.
CREATE TABLE ownership (record_key TEXT PRIMARY KEY, owner TEXT, manager TEXT, director TEXT, portfolio TEXT);

CREATE TABLE property (snapshot_date TEXT, entity_id TEXT, secondary_id TEXT, record_key TEXT, classification TEXT, rentable_sqft INTEGER, status TEXT, certificate_date TEXT);

CREATE VIEW property_checks AS SELECT snapshot_date, entity_id, secondary_id, record_key, CASE WHEN (1) AND (classification IS NULL OR classification = '') THEN 1 ELSE 0 END AS P01, CASE WHEN (1) THEN 1 ELSE 0 END AS P01_app, COALESCE(classification,'(blank)') AS P01_observed, CASE WHEN (1) AND (rentable_sqft <= 0) THEN 1 ELSE 0 END AS P02, CASE WHEN (1) THEN 1 ELSE 0 END AS P02_app, CAST(rentable_sqft AS TEXT) AS P02_observed, CASE WHEN (status = 'Active') AND (certificate_date IS NULL) THEN 1 ELSE 0 END AS P03, CASE WHEN (status = 'Active') THEN 1 ELSE 0 END AS P03_app, COALESCE(certificate_date,'(blank)') AS P03_observed FROM property;

CREATE TABLE leasing (snapshot_date TEXT, entity_id TEXT, secondary_id TEXT, record_key TEXT, tenant_name TEXT, start_date TEXT, end_date TEXT, status TEXT, signed_date TEXT);

CREATE VIEW leasing_checks AS SELECT snapshot_date, entity_id, secondary_id, record_key, CASE WHEN (1) AND (tenant_name IS NULL OR tenant_name = '') THEN 1 ELSE 0 END AS L01, CASE WHEN (1) THEN 1 ELSE 0 END AS L01_app, COALESCE(tenant_name,'(blank)') AS L01_observed, CASE WHEN (1) AND (end_date < start_date) THEN 1 ELSE 0 END AS L02, CASE WHEN (1) THEN 1 ELSE 0 END AS L02_app, start_date || ' / ' || end_date AS L02_observed, CASE WHEN (status = 'Executed') AND (signed_date IS NULL) THEN 1 ELSE 0 END AS L03, CASE WHEN (status = 'Executed') THEN 1 ELSE 0 END AS L03_app, COALESCE(signed_date,'(blank)') AS L03_observed FROM leasing;

CREATE TABLE accounting (snapshot_date TEXT, entity_id TEXT, secondary_id TEXT, record_key TEXT, invoice_number TEXT, amount INTEGER, status TEXT, approval_date TEXT);

CREATE VIEW accounting_checks AS SELECT snapshot_date, entity_id, secondary_id, record_key, CASE WHEN (1) AND (invoice_number IS NULL) THEN 1 ELSE 0 END AS A01, CASE WHEN (1) THEN 1 ELSE 0 END AS A01_app, COALESCE(invoice_number,'(blank)') AS A01_observed, CASE WHEN (1) AND (amount <= 0) THEN 1 ELSE 0 END AS A02, CASE WHEN (1) THEN 1 ELSE 0 END AS A02_app, CAST(amount AS TEXT) AS A02_observed, CASE WHEN (status = 'Posted') AND (approval_date IS NULL) THEN 1 ELSE 0 END AS A03, CASE WHEN (status = 'Posted') THEN 1 ELSE 0 END AS A03_app, COALESCE(approval_date,'(blank)') AS A03_observed FROM accounting;

CREATE TABLE capital (snapshot_date TEXT, entity_id TEXT, secondary_id TEXT, record_key TEXT, budget INTEGER, committed INTEGER, status TEXT, completion_date TEXT);

CREATE VIEW capital_checks AS SELECT snapshot_date, entity_id, secondary_id, record_key, CASE WHEN (1) AND (budget <= 0) THEN 1 ELSE 0 END AS C01, CASE WHEN (1) THEN 1 ELSE 0 END AS C01_app, CAST(budget AS TEXT) AS C01_observed, CASE WHEN (budget > 0) AND (committed > budget) THEN 1 ELSE 0 END AS C02, CASE WHEN (budget > 0) THEN 1 ELSE 0 END AS C02_app, CAST(committed AS TEXT) || ' / ' || CAST(budget AS TEXT) AS C02_observed, CASE WHEN (status = 'Closed') AND (completion_date IS NULL) THEN 1 ELSE 0 END AS C03, CASE WHEN (status = 'Closed') THEN 1 ELSE 0 END AS C03_app, COALESCE(completion_date,'(blank)') AS C03_observed FROM capital;

CREATE TABLE insurance (snapshot_date TEXT, entity_id TEXT, secondary_id TEXT, record_key TEXT, policy_number TEXT, expiry_date TEXT, status TEXT, coverage_limit INTEGER);

CREATE VIEW insurance_checks AS SELECT snapshot_date, entity_id, secondary_id, record_key, CASE WHEN (1) AND (policy_number IS NULL) THEN 1 ELSE 0 END AS I01, CASE WHEN (1) THEN 1 ELSE 0 END AS I01_app, COALESCE(policy_number,'(blank)') AS I01_observed, CASE WHEN (status = 'Active') AND (expiry_date < snapshot_date) THEN 1 ELSE 0 END AS I02, CASE WHEN (status = 'Active') THEN 1 ELSE 0 END AS I02_app, expiry_date AS I02_observed, CASE WHEN (1) AND (coverage_limit <= 0) THEN 1 ELSE 0 END AS I03, CASE WHEN (1) THEN 1 ELSE 0 END AS I03_app, CAST(coverage_limit AS TEXT) AS I03_observed FROM insurance;

CREATE VIEW rule_results AS
SELECT snapshot_date, entity_id, secondary_id, record_key, 'P01' AS rule_id, 'Property classification missing' AS rule_name, P01 AS rule_result, 'property' AS rule_source, P01_app AS applicable, 'Property' AS business_function, 'Medium' AS severity, P01_observed AS observed_value, 'Assigned classification' AS expected_value FROM property_checks
UNION ALL
SELECT snapshot_date, entity_id, secondary_id, record_key, 'P02' AS rule_id, 'Rentable area nonpositive' AS rule_name, P02 AS rule_result, 'property' AS rule_source, P02_app AS applicable, 'Property' AS business_function, 'High' AS severity, P02_observed AS observed_value, 'Greater than zero' AS expected_value FROM property_checks
UNION ALL
SELECT snapshot_date, entity_id, secondary_id, record_key, 'P03' AS rule_id, 'Active property certificate missing' AS rule_name, P03 AS rule_result, 'property' AS rule_source, P03_app AS applicable, 'Property' AS business_function, 'High' AS severity, P03_observed AS observed_value, 'Certificate date for active property' AS expected_value FROM property_checks
UNION ALL
SELECT snapshot_date, entity_id, secondary_id, record_key, 'L01' AS rule_id, 'Tenant name missing' AS rule_name, L01 AS rule_result, 'leasing' AS rule_source, L01_app AS applicable, 'Leasing' AS business_function, 'Medium' AS severity, L01_observed AS observed_value, 'Nonblank tenant name' AS expected_value FROM leasing_checks
UNION ALL
SELECT snapshot_date, entity_id, secondary_id, record_key, 'L02' AS rule_id, 'Lease dates reversed' AS rule_name, L02 AS rule_result, 'leasing' AS rule_source, L02_app AS applicable, 'Leasing' AS business_function, 'High' AS severity, L02_observed AS observed_value, 'End date on or after start' AS expected_value FROM leasing_checks
UNION ALL
SELECT snapshot_date, entity_id, secondary_id, record_key, 'L03' AS rule_id, 'Executed lease unsigned' AS rule_name, L03 AS rule_result, 'leasing' AS rule_source, L03_app AS applicable, 'Leasing' AS business_function, 'Critical' AS severity, L03_observed AS observed_value, 'Signature date for executed lease' AS expected_value FROM leasing_checks
UNION ALL
SELECT snapshot_date, entity_id, secondary_id, record_key, 'A01' AS rule_id, 'Invoice number missing' AS rule_name, A01 AS rule_result, 'accounting' AS rule_source, A01_app AS applicable, 'Accounting' AS business_function, 'Medium' AS severity, A01_observed AS observed_value, 'Invoice number assigned' AS expected_value FROM accounting_checks
UNION ALL
SELECT snapshot_date, entity_id, secondary_id, record_key, 'A02' AS rule_id, 'Invoice amount nonpositive' AS rule_name, A02 AS rule_result, 'accounting' AS rule_source, A02_app AS applicable, 'Accounting' AS business_function, 'High' AS severity, A02_observed AS observed_value, 'Amount greater than zero' AS expected_value FROM accounting_checks
UNION ALL
SELECT snapshot_date, entity_id, secondary_id, record_key, 'A03' AS rule_id, 'Posted invoice unapproved' AS rule_name, A03 AS rule_result, 'accounting' AS rule_source, A03_app AS applicable, 'Accounting' AS business_function, 'Critical' AS severity, A03_observed AS observed_value, 'Approval date for posted invoice' AS expected_value FROM accounting_checks
UNION ALL
SELECT snapshot_date, entity_id, secondary_id, record_key, 'C01' AS rule_id, 'Project budget nonpositive' AS rule_name, C01 AS rule_result, 'capital' AS rule_source, C01_app AS applicable, 'Capital Projects' AS business_function, 'High' AS severity, C01_observed AS observed_value, 'Approved budget greater than zero' AS expected_value FROM capital_checks
UNION ALL
SELECT snapshot_date, entity_id, secondary_id, record_key, 'C02' AS rule_id, 'Commitments exceed budget' AS rule_name, C02 AS rule_result, 'capital' AS rule_source, C02_app AS applicable, 'Capital Projects' AS business_function, 'High' AS severity, C02_observed AS observed_value, 'Commitments no greater than budget' AS expected_value FROM capital_checks
UNION ALL
SELECT snapshot_date, entity_id, secondary_id, record_key, 'C03' AS rule_id, 'Closed project completion missing' AS rule_name, C03 AS rule_result, 'capital' AS rule_source, C03_app AS applicable, 'Capital Projects' AS business_function, 'Medium' AS severity, C03_observed AS observed_value, 'Completion date for closed project' AS expected_value FROM capital_checks
UNION ALL
SELECT snapshot_date, entity_id, secondary_id, record_key, 'I01' AS rule_id, 'Policy number missing' AS rule_name, I01 AS rule_result, 'insurance' AS rule_source, I01_app AS applicable, 'Insurance' AS business_function, 'Medium' AS severity, I01_observed AS observed_value, 'Policy number assigned' AS expected_value FROM insurance_checks
UNION ALL
SELECT snapshot_date, entity_id, secondary_id, record_key, 'I02' AS rule_id, 'Active policy expired' AS rule_name, I02 AS rule_result, 'insurance' AS rule_source, I02_app AS applicable, 'Insurance' AS business_function, 'Critical' AS severity, I02_observed AS observed_value, 'Expiry on or after snapshot date' AS expected_value FROM insurance_checks
UNION ALL
SELECT snapshot_date, entity_id, secondary_id, record_key, 'I03' AS rule_id, 'Coverage limit nonpositive' AS rule_name, I03 AS rule_result, 'insurance' AS rule_source, I03_app AS applicable, 'Insurance' AS business_function, 'High' AS severity, I03_observed AS observed_value, 'Positive coverage limit' AS expected_value FROM insurance_checks;

CREATE VIEW dim_reporting AS SELECT r.*, o.owner, o.manager, o.director, o.portfolio FROM rule_results r JOIN ownership o ON r.record_key=o.record_key;
