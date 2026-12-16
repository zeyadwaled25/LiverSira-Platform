# revision head: 65001 cases, 20050 care links; the doctor has 5000 cases
# indexes on cases/care_links: care_links_invite_token_hash_key, care_links_pkey, cases_pkey, ix_care_links_doctor_user_id, ix_care_links_patient_id, ix_cases_created_at, ix_cases_expires_at, ix_cases_patient_id_created_at_id, ix_cases_review_priority, ix_cases_user_id_created_at_id

## GET /api/cases?limit=20

```sql
SELECT care_links.id, care_links.patient_id, care_links.doctor_user_id, care_links.status, care_links.invite_token_hash, care_links.invite_expires_at, care_links.created_at, care_links.accepted_at, care_links.ended_at, care_links.ended_by_user_id, care_links.end_reason FROM care_links WHERE care_links.doctor_user_id = %(doctor_user_id_1)s::INTEGER AND care_links.status = %(status_1)s::VARCHAR
```
```
Index Scan using ix_care_links_doctor_user_id on care_links  (cost=0.29..10.29 rows=79 width=716) (actual time=0.011..0.025 rows=50 loops=1)
  Index Cond: (doctor_user_id = 2)
  Filter: ((status)::text = 'ACTIVE'::text)
  Buffers: shared hit=4
Planning Time: 0.054 ms
Execution Time: 0.037 ms
```

```sql
SELECT patient_profiles.id, patient_profiles.public_ref, patient_profiles.user_id, patient_profiles.display_name, patient_profiles.birth_year, patient_profiles.sex, patient_profiles.synthetic, patient_profiles.created_by_user_id, patient_profiles.created_at FROM patient_profiles WHERE patient_profiles.id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(p
```
```
Index Scan using patient_profiles_pkey on patient_profiles  (cost=0.29..159.25 rows=50 width=53) (actual time=0.009..0.045 rows=50 loops=1)
  Index Cond: (id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
  Buffers: shared hit=101
Planning Time: 0.077 ms
Execution Time: 0.053 ms
```

```sql
SELECT consent_records.patient_id, consent_records.id, consent_records.purpose, consent_records.version, consent_records.status, consent_records.method, consent_records.recorded_by_user_id, consent_records.created_at FROM consent_records WHERE consent_records.patient_id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(primary_keys_4)s::INTEGER, %(primary
```
```
Sort  (cost=2.68..2.76 rows=32 width=61) (actual time=0.031..0.034 rows=50 loops=1)
  Sort Key: id
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=1
  ->  Seq Scan on consent_records  (cost=0.12..1.88 rows=32 width=61) (actual time=0.007..0.016 rows=50 loops=1)
        Filter: (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
        Buffers: shared hit=1
Planning Time: 0.080 ms
Execution Time: 0.043 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=4100.60..4100.61 rows=1 width=8) (actual time=2.104..2.105 rows=1 loops=1)
  Buffers: shared hit=327
  ->  Bitmap Heap Scan on cases  (cost=188.42..4087.77 rows=5130 width=0) (actual time=0.315..1.818 rows=5001 loops=1)
        Recheck Cond: (user_id = 2)
        Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
        Heap Blocks: exact=290
        Buffers: shared hit=327
        ->  Bitmap Index Scan on ix_cases_user_id_created_at_id  (cost=0.00..187.01 rows=5146 width=0) (actual time=0.282..0.282 rows=5201 loops=1)
              Index Cond: (user_id = 2)
              Buffers: shared hit=37
Planning Time: 0.110 ms
Execution Time: 2.119 ms
```

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.image_type, cases.image_sha256, cases.report_text, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.content, cases.created_at, cases.liver_confirmed, cases.visibility_state, cases.case_type, cases.review_state, cases.updated_at, cases.data_attestation, cases.expires_at, ca
```
```
Limit  (cost=0.54..47.65 rows=20 width=1021) (actual time=0.024..0.056 rows=20 loops=1)
  Buffers: shared hit=23
  ->  Nested Loop Left Join  (cost=0.54..12083.37 rows=5130 width=1021) (actual time=0.023..0.053 rows=20 loops=1)
        Buffers: shared hit=23
        ->  Index Scan using ix_cases_user_id_created_at_id on cases  (cost=0.54..12012.09 rows=5130 width=413) (actual time=0.015..0.038 rows=20 loops=1)
              Index Cond: (user_id = 2)
              Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
              Buffers: shared hit=22
        ->  Materialize  (cost=0.00..7.16 rows=1 width=608) (actual time=0.000..0.000 rows=1 loops=20)
              Buffers: shared hit=1
              ->  Seq Scan on users users_1  (cost=0.00..7.15 rows=1 width=608) (actual time=0.004..0.004 rows=1 loops=1)
                    Filter: (id = 2)
                    Rows Removed by Filter: 1
                    Buffers: shared hit=1
Planning Time: 0.231 ms
Execution Time: 0.079 ms
```

## GET /api/cases?limit=20&offset=1000

```sql
SELECT care_links.id, care_links.patient_id, care_links.doctor_user_id, care_links.status, care_links.invite_token_hash, care_links.invite_expires_at, care_links.created_at, care_links.accepted_at, care_links.ended_at, care_links.ended_by_user_id, care_links.end_reason FROM care_links WHERE care_links.doctor_user_id = %(doctor_user_id_1)s::INTEGER AND care_links.status = %(status_1)s::VARCHAR
```
```
Index Scan using ix_care_links_doctor_user_id on care_links  (cost=0.29..10.29 rows=79 width=716) (actual time=0.010..0.023 rows=50 loops=1)
  Index Cond: (doctor_user_id = 2)
  Filter: ((status)::text = 'ACTIVE'::text)
  Buffers: shared hit=4
Planning Time: 0.052 ms
Execution Time: 0.033 ms
```

```sql
SELECT patient_profiles.id, patient_profiles.public_ref, patient_profiles.user_id, patient_profiles.display_name, patient_profiles.birth_year, patient_profiles.sex, patient_profiles.synthetic, patient_profiles.created_by_user_id, patient_profiles.created_at FROM patient_profiles WHERE patient_profiles.id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(p
```
```
Index Scan using patient_profiles_pkey on patient_profiles  (cost=0.29..159.25 rows=50 width=53) (actual time=0.009..0.047 rows=50 loops=1)
  Index Cond: (id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
  Buffers: shared hit=101
Planning Time: 0.073 ms
Execution Time: 0.055 ms
```

```sql
SELECT consent_records.patient_id, consent_records.id, consent_records.purpose, consent_records.version, consent_records.status, consent_records.method, consent_records.recorded_by_user_id, consent_records.created_at FROM consent_records WHERE consent_records.patient_id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(primary_keys_4)s::INTEGER, %(primary
```
```
Sort  (cost=2.68..2.76 rows=32 width=61) (actual time=0.029..0.032 rows=50 loops=1)
  Sort Key: id
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=1
  ->  Seq Scan on consent_records  (cost=0.12..1.88 rows=32 width=61) (actual time=0.006..0.014 rows=50 loops=1)
        Filter: (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
        Buffers: shared hit=1
Planning Time: 0.075 ms
Execution Time: 0.040 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=4100.60..4100.61 rows=1 width=8) (actual time=2.008..2.009 rows=1 loops=1)
  Buffers: shared hit=327
  ->  Bitmap Heap Scan on cases  (cost=188.42..4087.77 rows=5130 width=0) (actual time=0.302..1.724 rows=5001 loops=1)
        Recheck Cond: (user_id = 2)
        Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
        Heap Blocks: exact=290
        Buffers: shared hit=327
        ->  Bitmap Index Scan on ix_cases_user_id_created_at_id  (cost=0.00..187.01 rows=5146 width=0) (actual time=0.268..0.268 rows=5154 loops=1)
              Index Cond: (user_id = 2)
              Buffers: shared hit=37
Planning Time: 0.109 ms
Execution Time: 2.025 ms
```

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.image_type, cases.image_sha256, cases.report_text, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.content, cases.created_at, cases.liver_confirmed, cases.visibility_state, cases.case_type, cases.review_state, cases.updated_at, cases.data_attestation, cases.expires_at, ca
```
```
Limit  (cost=2355.87..2402.97 rows=20 width=1021) (actual time=1.267..1.290 rows=20 loops=1)
  Buffers: shared hit=1028
  ->  Nested Loop Left Join  (cost=0.54..12083.37 rows=5130 width=1021) (actual time=0.021..1.245 rows=1020 loops=1)
        Buffers: shared hit=1028
        ->  Index Scan using ix_cases_user_id_created_at_id on cases  (cost=0.54..12012.09 rows=5130 width=413) (actual time=0.014..0.914 rows=1020 loops=1)
              Index Cond: (user_id = 2)
              Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
              Buffers: shared hit=1027
        ->  Materialize  (cost=0.00..7.16 rows=1 width=608) (actual time=0.000..0.000 rows=1 loops=1020)
              Buffers: shared hit=1
              ->  Seq Scan on users users_1  (cost=0.00..7.15 rows=1 width=608) (actual time=0.003..0.003 rows=1 loops=1)
                    Filter: (id = 2)
                    Rows Removed by Filter: 1
                    Buffers: shared hit=1
Planning Time: 0.199 ms
Execution Time: 1.312 ms
```

## GET /api/cases?review=pending&days=30

```sql
SELECT care_links.id, care_links.patient_id, care_links.doctor_user_id, care_links.status, care_links.invite_token_hash, care_links.invite_expires_at, care_links.created_at, care_links.accepted_at, care_links.ended_at, care_links.ended_by_user_id, care_links.end_reason FROM care_links WHERE care_links.doctor_user_id = %(doctor_user_id_1)s::INTEGER AND care_links.status = %(status_1)s::VARCHAR
```
```
Index Scan using ix_care_links_doctor_user_id on care_links  (cost=0.29..10.29 rows=79 width=716) (actual time=0.011..0.025 rows=50 loops=1)
  Index Cond: (doctor_user_id = 2)
  Filter: ((status)::text = 'ACTIVE'::text)
  Buffers: shared hit=4
Planning Time: 0.065 ms
Execution Time: 0.036 ms
```

```sql
SELECT patient_profiles.id, patient_profiles.public_ref, patient_profiles.user_id, patient_profiles.display_name, patient_profiles.birth_year, patient_profiles.sex, patient_profiles.synthetic, patient_profiles.created_by_user_id, patient_profiles.created_at FROM patient_profiles WHERE patient_profiles.id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(p
```
```
Index Scan using patient_profiles_pkey on patient_profiles  (cost=0.29..159.25 rows=50 width=53) (actual time=0.012..0.049 rows=50 loops=1)
  Index Cond: (id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
  Buffers: shared hit=101
Planning Time: 0.083 ms
Execution Time: 0.057 ms
```

```sql
SELECT consent_records.patient_id, consent_records.id, consent_records.purpose, consent_records.version, consent_records.status, consent_records.method, consent_records.recorded_by_user_id, consent_records.created_at FROM consent_records WHERE consent_records.patient_id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(primary_keys_4)s::INTEGER, %(primary
```
```
Sort  (cost=2.68..2.76 rows=32 width=61) (actual time=0.035..0.038 rows=50 loops=1)
  Sort Key: id
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=1
  ->  Seq Scan on consent_records  (cost=0.12..1.88 rows=32 width=61) (actual time=0.008..0.017 rows=50 loops=1)
        Filter: (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
        Buffers: shared hit=1
Planning Time: 0.081 ms
Execution Time: 0.047 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=657.14..657.15 rows=1 width=8) (actual time=0.302..0.303 rows=1 loops=1)
  Buffers: shared hit=154
  ->  Bitmap Heap Scan on cases  (cost=10.56..656.86 rows=112 width=0) (actual time=0.046..0.291 rows=114 loops=1)
        Recheck Cond: ((user_id = 2) AND (created_at >= '2026-11-16 18:42:42.159018+00'::timestamp with time zone))
        Filter: (((review_state)::text = 'NOT_STARTED'::text) AND ((image_status)::text = 'ok'::text) AND ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))))
        Rows Removed by Filter: 97
        Heap Blocks: exact=150
        Buffers: shared hit=154
        ->  Bitmap Index Scan on ix_cases_user_id_created_at_id  (cost=0.00..10.40 rows=199 width=0) (actual time=0.026..0.026 rows=211 loops=1)
              Index Cond: ((user_id = 2) AND (created_at >= '2026-11-16 18:42:42.159018+00'::timestamp with time zone))
              Buffers: shared hit=4
Planning Time: 0.148 ms
Execution Time: 0.343 ms
```

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.image_type, cases.image_sha256, cases.report_text, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.content, cases.created_at, cases.liver_confirmed, cases.visibility_state, cases.case_type, cases.review_state, cases.updated_at, cases.data_attestation, cases.expires_at, ca
```
```
Limit  (cost=0.54..139.75 rows=20 width=1021) (actual time=0.027..0.076 rows=20 loops=1)
  Buffers: shared hit=45
  ->  Nested Loop Left Join  (cost=0.54..780.14 rows=112 width=1021) (actual time=0.026..0.073 rows=20 loops=1)
        Buffers: shared hit=45
        ->  Index Scan using ix_cases_user_id_created_at_id on cases  (cost=0.54..771.58 rows=112 width=413) (actual time=0.018..0.058 rows=20 loops=1)
              Index Cond: ((user_id = 2) AND (created_at >= '2026-11-16 18:42:42.159018+00'::timestamp with time zone))
              Filter: (((review_state)::text = 'NOT_STARTED'::text) AND ((image_status)::text = 'ok'::text) AND ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))))
              Rows Removed by Filter: 22
              Buffers: shared hit=44
        ->  Materialize  (cost=0.00..7.16 rows=1 width=608) (actual time=0.000..0.000 rows=1 loops=20)
              Buffers: shared hit=1
              ->  Seq Scan on users users_1  (cost=0.00..7.15 rows=1 width=608) (actual time=0.003..0.004 rows=1 loops=1)
                    Filter: (id = 2)
                    Rows Removed by Filter: 1
                    Buffers: shared hit=1
Planning Time: 0.243 ms
Execution Time: 0.100 ms
```

## GET /api/cases?patient_id

```sql
SELECT care_links.id, care_links.patient_id, care_links.doctor_user_id, care_links.status, care_links.invite_token_hash, care_links.invite_expires_at, care_links.created_at, care_links.accepted_at, care_links.ended_at, care_links.ended_by_user_id, care_links.end_reason FROM care_links WHERE care_links.doctor_user_id = %(doctor_user_id_1)s::INTEGER AND care_links.status = %(status_1)s::VARCHAR
```
```
Index Scan using ix_care_links_doctor_user_id on care_links  (cost=0.29..10.29 rows=79 width=716) (actual time=0.011..0.020 rows=50 loops=1)
  Index Cond: (doctor_user_id = 2)
  Filter: ((status)::text = 'ACTIVE'::text)
  Buffers: shared hit=4
Planning Time: 0.048 ms
Execution Time: 0.028 ms
```

```sql
SELECT patient_profiles.id, patient_profiles.public_ref, patient_profiles.user_id, patient_profiles.display_name, patient_profiles.birth_year, patient_profiles.sex, patient_profiles.synthetic, patient_profiles.created_by_user_id, patient_profiles.created_at FROM patient_profiles WHERE patient_profiles.id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(p
```
```
Index Scan using patient_profiles_pkey on patient_profiles  (cost=0.29..159.25 rows=50 width=53) (actual time=0.008..0.030 rows=50 loops=1)
  Index Cond: (id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
  Buffers: shared hit=101
Planning Time: 0.054 ms
Execution Time: 0.036 ms
```

```sql
SELECT consent_records.patient_id, consent_records.id, consent_records.purpose, consent_records.version, consent_records.status, consent_records.method, consent_records.recorded_by_user_id, consent_records.created_at FROM consent_records WHERE consent_records.patient_id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(primary_keys_4)s::INTEGER, %(primary
```
```
Sort  (cost=2.68..2.76 rows=32 width=61) (actual time=0.023..0.025 rows=50 loops=1)
  Sort Key: id
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=1
  ->  Seq Scan on consent_records  (cost=0.12..1.88 rows=32 width=61) (actual time=0.006..0.011 rows=50 loops=1)
        Filter: (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
        Buffers: shared hit=1
Planning Time: 0.125 ms
Execution Time: 0.033 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.patient_id = %(patient_id_1)s::INTEGER AND cases.patient_id = %(patient_id_2)s::INTEGER
```
```
Aggregate  (cost=16.45..16.46 rows=1 width=8) (actual time=0.050..0.050 rows=1 loops=1)
  Buffers: shared hit=4
  ->  Index Only Scan using ix_cases_patient_id_created_at_id on cases  (cost=0.41..15.95 rows=202 width=0) (actual time=0.020..0.035 rows=200 loops=1)
        Index Cond: (patient_id = 1)
        Heap Fetches: 0
        Buffers: shared hit=4
Planning Time: 0.059 ms
Execution Time: 0.064 ms
```

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.image_type, cases.image_sha256, cases.report_text, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.content, cases.created_at, cases.liver_confirmed, cases.visibility_state, cases.case_type, cases.review_state, cases.updated_at, cases.data_attestation, cases.expires_at, ca
```
```
Limit  (cost=0.57..40.73 rows=20 width=1021) (actual time=0.020..0.054 rows=20 loops=1)
  Buffers: shared hit=23
  ->  Nested Loop Left Join  (cost=0.57..406.19 rows=202 width=1021) (actual time=0.019..0.051 rows=20 loops=1)
        Buffers: shared hit=23
        ->  Index Scan using ix_cases_patient_id_created_at_id on cases  (cost=0.41..365.14 rows=202 width=413) (actual time=0.011..0.033 rows=20 loops=1)
              Index Cond: (patient_id = 1)
              Buffers: shared hit=21
        ->  Memoize  (cost=0.15..0.29 rows=1 width=608) (actual time=0.000..0.000 rows=1 loops=20)
              Cache Key: cases.user_id
              Cache Mode: logical
              Hits: 19  Misses: 1  Evictions: 0  Overflows: 0  Memory Usage: 1kB
              Buffers: shared hit=2
              ->  Index Scan using users_pkey on users users_1  (cost=0.14..0.28 rows=1 width=608) (actual time=0.002..0.002 rows=1 loops=1)
                    Index Cond: (id = cases.user_id)
                    Buffers: shared hit=2
Planning:
  Buffers: shared hit=12
Planning Time: 0.203 ms
Execution Time: 0.078 ms
```

## GET /api/dashboard

```sql
SELECT care_links.id, care_links.patient_id, care_links.doctor_user_id, care_links.status, care_links.invite_token_hash, care_links.invite_expires_at, care_links.created_at, care_links.accepted_at, care_links.ended_at, care_links.ended_by_user_id, care_links.end_reason FROM care_links WHERE care_links.doctor_user_id = %(doctor_user_id_1)s::INTEGER AND care_links.status = %(status_1)s::VARCHAR
```
```
Index Scan using ix_care_links_doctor_user_id on care_links  (cost=0.29..10.29 rows=79 width=716) (actual time=0.011..0.024 rows=50 loops=1)
  Index Cond: (doctor_user_id = 2)
  Filter: ((status)::text = 'ACTIVE'::text)
  Buffers: shared hit=4
Planning Time: 0.055 ms
Execution Time: 0.035 ms
```

```sql
SELECT patient_profiles.id, patient_profiles.public_ref, patient_profiles.user_id, patient_profiles.display_name, patient_profiles.birth_year, patient_profiles.sex, patient_profiles.synthetic, patient_profiles.created_by_user_id, patient_profiles.created_at FROM patient_profiles WHERE patient_profiles.id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(p
```
```
Index Scan using patient_profiles_pkey on patient_profiles  (cost=0.29..159.25 rows=50 width=53) (actual time=0.010..0.047 rows=50 loops=1)
  Index Cond: (id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
  Buffers: shared hit=101
Planning Time: 0.075 ms
Execution Time: 0.055 ms
```

```sql
SELECT consent_records.patient_id, consent_records.id, consent_records.purpose, consent_records.version, consent_records.status, consent_records.method, consent_records.recorded_by_user_id, consent_records.created_at FROM consent_records WHERE consent_records.patient_id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(primary_keys_4)s::INTEGER, %(primary
```
```
Sort  (cost=2.68..2.76 rows=32 width=61) (actual time=0.032..0.035 rows=50 loops=1)
  Sort Key: id
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=1
  ->  Seq Scan on consent_records  (cost=0.12..1.88 rows=32 width=61) (actual time=0.007..0.015 rows=50 loops=1)
        Filter: (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
        Buffers: shared hit=1
Planning Time: 0.079 ms
Execution Time: 0.044 ms
```

```sql
SELECT care_links.id, care_links.patient_id, care_links.doctor_user_id, care_links.status, care_links.invite_token_hash, care_links.invite_expires_at, care_links.created_at, care_links.accepted_at, care_links.ended_at, care_links.ended_by_user_id, care_links.end_reason FROM care_links WHERE care_links.doctor_user_id = %(doctor_user_id_1)s::INTEGER AND care_links.status = %(status_1)s::VARCHAR
```
```
Index Scan using ix_care_links_doctor_user_id on care_links  (cost=0.29..10.29 rows=1 width=716) (actual time=0.020..0.020 rows=0 loops=1)
  Index Cond: (doctor_user_id = 2)
  Filter: ((status)::text = 'INVITED'::text)
  Rows Removed by Filter: 50
  Buffers: shared hit=4
Planning Time: 0.067 ms
Execution Time: 0.026 ms
```

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.image_type, cases.image_sha256, cases.report_text, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.content, cases.created_at, cases.liver_confirmed, cases.visibility_state, cases.case_type, cases.review_state, cases.updated_at, cases.data_attestation, cases.expires_at, ca
```
```
Limit  (cost=0.54..14.67 rows=6 width=1021) (actual time=0.021..0.029 rows=6 loops=1)
  Buffers: shared hit=9
  ->  Nested Loop Left Join  (cost=0.54..12083.37 rows=5130 width=1021) (actual time=0.020..0.028 rows=6 loops=1)
        Buffers: shared hit=9
        ->  Index Scan using ix_cases_user_id_created_at_id on cases  (cost=0.54..12012.09 rows=5130 width=413) (actual time=0.012..0.017 rows=6 loops=1)
              Index Cond: (user_id = 2)
              Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
              Buffers: shared hit=8
        ->  Materialize  (cost=0.00..7.16 rows=1 width=608) (actual time=0.001..0.001 rows=1 loops=6)
              Buffers: shared hit=1
              ->  Seq Scan on users users_1  (cost=0.00..7.15 rows=1 width=608) (actual time=0.003..0.003 rows=1 loops=1)
                    Filter: (id = 2)
                    Rows Removed by Filter: 1
                    Buffers: shared hit=1
Planning Time: 0.203 ms
Execution Time: 0.050 ms
```

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.image_type, cases.image_sha256, cases.report_text, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.content, cases.created_at, cases.liver_confirmed, cases.visibility_state, cases.case_type, cases.review_state, cases.updated_at, cases.data_attestation, cases.expires_at, ca
```
```
Limit  (cost=4119.63..4119.64 rows=5 width=1025) (actual time=4.617..4.620 rows=5 loops=1)
  Buffers: shared hit=356
  ->  Sort  (cost=4119.63..4123.45 rows=1527 width=1025) (actual time=4.616..4.618 rows=5 loops=1)
        Sort Key: (CASE WHEN (cases.review_priority IS NULL) THEN 1 ELSE 0 END), cases.review_priority, cases.created_at DESC, cases.id DESC
        Sort Method: top-N heapsort  Memory: 32kB
        Buffers: shared hit=356
        ->  Nested Loop Left Join  (cost=544.34..4094.27 rows=1527 width=1025) (actual time=1.448..3.052 rows=1492 loops=1)
              Buffers: shared hit=356
              ->  Bitmap Heap Scan on cases  (cost=544.34..4068.03 rows=1527 width=413) (actual time=1.435..2.513 rows=1492 loops=1)
                    Recheck Cond: ((user_id = 2) AND (review_priority IS NOT NULL))
                    Filter: (((review_state)::text = 'NOT_STARTED'::text) AND ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))))
                    Rows Removed by Filter: 989
                    Heap Blocks: exact=290
                    Buffers: shared hit=355
                    ->  BitmapAnd  (cost=544.21..544.21 rows=2574 width=0) (actual time=1.398..1.398 rows=0 loops=1)
                          Buffers: shared hit=65
                          ->  Bitmap Index Scan on ix_cases_user_id_created_at_id  (cost=0.00..187.01 rows=5146 width=0) (actual time=0.258..0.258 rows=5154 loops=1)
                                Index Cond: (user_id = 2)
                                Buffers: shared hit=37
                          ->  Bitmap Index Scan on ix_cases_review_priority  (cost=0.00..356.19 rows=32520 width=0) (actual time=1.131..1.131 rows=32468 loops=1)
                                Index Cond: (review_priority IS NOT NULL)
                                Buffers: shared hit=28
              ->  Materialize  (cost=0.00..7.16 rows=1 width=608) (actual time=0.000..0.000 rows=1 loops=1492)
                    Buffers: shared hit=1
                    ->  Seq Scan on users users_1  (cost=0.00..7.15 rows=1 width=608) (actual time=0.006..0.006 rows=1 loops=1)
                          Filter: (id = 2)
                          Rows Removed by Filter: 1
                          Buffers: shared hit=1
Planning Time: 0.207 ms
Execution Time: 4.656 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=4100.60..4100.61 rows=1 width=8) (actual time=1.758..1.758 rows=1 loops=1)
  Buffers: shared hit=327
  ->  Bitmap Heap Scan on cases  (cost=188.42..4087.77 rows=5130 width=0) (actual time=0.283..1.481 rows=5001 loops=1)
        Recheck Cond: (user_id = 2)
        Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
        Heap Blocks: exact=290
        Buffers: shared hit=327
        ->  Bitmap Index Scan on ix_cases_user_id_created_at_id  (cost=0.00..187.01 rows=5146 width=0) (actual time=0.246..0.247 rows=5154 loops=1)
              Index Cond: (user_id = 2)
              Buffers: shared hit=37
Planning Time: 0.118 ms
Execution Time: 1.773 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=156.80..156.81 rows=1 width=8) (actual time=0.077..0.077 rows=1 loops=1)
  Buffers: shared hit=39
  ->  Bitmap Heap Scan on cases  (cost=4.96..156.70 rows=41 width=0) (actual time=0.014..0.072 rows=44 loops=1)
        Recheck Cond: ((user_id = 2) AND (created_at >= '2026-12-09 18:42:42.217028+00'::timestamp with time zone))
        Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
        Heap Blocks: exact=36
        Buffers: shared hit=39
        ->  Bitmap Index Scan on ix_cases_user_id_created_at_id  (cost=0.00..4.83 rows=41 width=0) (actual time=0.007..0.007 rows=44 loops=1)
              Index Cond: ((user_id = 2) AND (created_at >= '2026-12-09 18:42:42.217028+00'::timestamp with time zone))
              Buffers: shared hit=3
Planning:
  Buffers: shared hit=3
Planning Time: 0.147 ms
Execution Time: 0.089 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=4068.53..4068.54 rows=1 width=8) (actual time=2.324..2.325 rows=1 loops=1)
  Buffers: shared hit=355
  ->  Bitmap Heap Scan on cases  (cost=544.86..4062.11 rows=2567 width=0) (actual time=1.356..2.183 rows=2481 loops=1)
        Recheck Cond: ((user_id = 2) AND (review_priority IS NOT NULL))
        Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
        Heap Blocks: exact=290
        Buffers: shared hit=355
        ->  BitmapAnd  (cost=544.73..544.73 rows=2574 width=0) (actual time=1.325..1.325 rows=0 loops=1)
              Buffers: shared hit=65
              ->  Bitmap Index Scan on ix_cases_user_id_created_at_id  (cost=0.00..187.01 rows=5146 width=0) (actual time=0.218..0.218 rows=5154 loops=1)
                    Index Cond: (user_id = 2)
                    Buffers: shared hit=37
              ->  Bitmap Index Scan on ix_cases_review_priority  (cost=0.00..356.19 rows=32520 width=0) (actual time=1.098..1.098 rows=32468 loops=1)
                    Index Cond: (review_priority IS NOT NULL)
                    Buffers: shared hit=28
Planning Time: 0.142 ms
Execution Time: 2.340 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=2338.97..2338.98 rows=1 width=8) (actual time=1.267..1.268 rows=1 loops=1)
  Buffers: shared hit=323
  ->  Bitmap Heap Scan on cases  (cost=309.13..2337.70 rows=508 width=0) (actual time=0.885..1.234 rows=514 loops=1)
        Recheck Cond: ((review_priority = 1) AND (user_id = 2))
        Filter: (((review_state)::text = 'NOT_STARTED'::text) AND ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))))
        Rows Removed by Filter: 316
        Heap Blocks: exact=276
        Buffers: shared hit=323
        ->  BitmapAnd  (cost=309.01..309.01 rows=857 width=0) (actual time=0.847..0.848 rows=0 loops=1)
              Buffers: shared hit=47
              ->  Bitmap Index Scan on ix_cases_review_priority  (cost=0.00..121.49 rows=10827 width=0) (actual time=0.480..0.480 rows=10813 loops=1)
                    Index Cond: (review_priority = 1)
                    Buffers: shared hit=10
              ->  Bitmap Index Scan on ix_cases_user_id_created_at_id  (cost=0.00..187.01 rows=5146 width=0) (actual time=0.214..0.214 rows=5154 loops=1)
                    Index Cond: (user_id = 2)
                    Buffers: shared hit=37
Planning Time: 0.137 ms
Execution Time: 1.284 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=4120.17..4120.18 rows=1 width=8) (actual time=1.675..1.676 rows=1 loops=1)
  Buffers: shared hit=327
  ->  Bitmap Heap Scan on cases  (cost=187.86..4112.94 rows=2893 width=0) (actual time=0.250..1.480 rows=2882 loops=1)
        Recheck Cond: (user_id = 2)
        Filter: (((review_state)::text = 'NOT_STARTED'::text) AND ((image_status)::text = 'ok'::text) AND ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))))
        Rows Removed by Filter: 2119
        Heap Blocks: exact=290
        Buffers: shared hit=327
        ->  Bitmap Index Scan on ix_cases_user_id_created_at_id  (cost=0.00..187.01 rows=5146 width=0) (actual time=0.218..0.218 rows=5154 loops=1)
              Index Cond: (user_id = 2)
              Buffers: shared hit=37
Planning Time: 0.119 ms
Execution Time: 1.689 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=258.45..258.46 rows=1 width=8) (actual time=0.313..0.314 rows=1 loops=1)
  Buffers: shared hit=52
  ->  Bitmap Heap Scan on cases  (cost=197.32..258.41 rows=16 width=0) (actual time=0.241..0.301 rows=200 loops=1)
        Recheck Cond: ((patient_id IS NOT NULL) AND (user_id = 2))
        Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
        Heap Blocks: exact=12
        Buffers: shared hit=52
        ->  BitmapAnd  (cost=197.20..197.20 rows=16 width=0) (actual time=0.233..0.233 rows=0 loops=1)
              Buffers: shared hit=40
              ->  Bitmap Index Scan on ix_cases_patient_id_created_at_id  (cost=0.00..9.93 rows=202 width=0) (actual time=0.015..0.015 rows=200 loops=1)
                    Index Cond: (patient_id IS NOT NULL)
                    Buffers: shared hit=3
              ->  Bitmap Index Scan on ix_cases_user_id_created_at_id  (cost=0.00..187.01 rows=5146 width=0) (actual time=0.216..0.216 rows=5154 loops=1)
                    Index Cond: (user_id = 2)
                    Buffers: shared hit=37
Planning Time: 0.125 ms
Execution Time: 0.327 ms
```

## GET /api/patients

```sql
SELECT care_links.id, care_links.patient_id, care_links.doctor_user_id, care_links.status, care_links.invite_token_hash, care_links.invite_expires_at, care_links.created_at, care_links.accepted_at, care_links.ended_at, care_links.ended_by_user_id, care_links.end_reason FROM care_links WHERE care_links.doctor_user_id = %(doctor_user_id_1)s::INTEGER ORDER BY care_links.id DESC
```
```
Sort  (cost=13.36..13.61 rows=100 width=716) (actual time=0.031..0.034 rows=50 loops=1)
  Sort Key: id DESC
  Sort Method: quicksort  Memory: 28kB
  Buffers: shared hit=4
  ->  Index Scan using ix_care_links_doctor_user_id on care_links  (cost=0.29..10.04 rows=100 width=716) (actual time=0.011..0.022 rows=50 loops=1)
        Index Cond: (doctor_user_id = 2)
        Buffers: shared hit=4
Planning Time: 0.063 ms
Execution Time: 0.046 ms
```

```sql
SELECT patient_profiles.id, patient_profiles.public_ref, patient_profiles.user_id, patient_profiles.display_name, patient_profiles.birth_year, patient_profiles.sex, patient_profiles.synthetic, patient_profiles.created_by_user_id, patient_profiles.created_at FROM patient_profiles WHERE patient_profiles.id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(p
```
```
Index Scan using patient_profiles_pkey on patient_profiles  (cost=0.29..159.25 rows=50 width=53) (actual time=0.013..0.049 rows=50 loops=1)
  Index Cond: (id = ANY ('{50,49,48,47,46,45,44,43,42,41,40,39,38,37,36,35,34,33,32,31,30,29,28,27,26,25,24,23,22,21,20,19,18,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2,1}'::integer[]))
  Buffers: shared hit=101
Planning Time: 0.077 ms
Execution Time: 0.057 ms
```

```sql
SELECT consent_records.patient_id, consent_records.id, consent_records.purpose, consent_records.version, consent_records.status, consent_records.method, consent_records.recorded_by_user_id, consent_records.created_at FROM consent_records WHERE consent_records.patient_id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(primary_keys_4)s::INTEGER, %(primary
```
```
Sort  (cost=2.68..2.76 rows=32 width=61) (actual time=0.029..0.032 rows=50 loops=1)
  Sort Key: id
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=1
  ->  Seq Scan on consent_records  (cost=0.12..1.88 rows=32 width=61) (actual time=0.007..0.015 rows=50 loops=1)
        Filter: (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
        Buffers: shared hit=1
Planning Time: 0.079 ms
Execution Time: 0.041 ms
```

## GET /api/patients/{id}/record

```sql
SELECT patient_profiles.id, patient_profiles.public_ref, patient_profiles.user_id, patient_profiles.display_name, patient_profiles.birth_year, patient_profiles.sex, patient_profiles.synthetic, patient_profiles.created_by_user_id, patient_profiles.created_at FROM patient_profiles WHERE patient_profiles.id = %(pk_1)s::INTEGER
```
```
Index Scan using patient_profiles_pkey on patient_profiles  (cost=0.29..8.30 rows=1 width=53) (actual time=0.014..0.015 rows=1 loops=1)
  Index Cond: (id = 1)
  Buffers: shared hit=3
Planning Time: 0.103 ms
Execution Time: 0.026 ms
```

```sql
SELECT care_links.id, care_links.patient_id, care_links.doctor_user_id, care_links.status, care_links.invite_token_hash, care_links.invite_expires_at, care_links.created_at, care_links.accepted_at, care_links.ended_at, care_links.ended_by_user_id, care_links.end_reason FROM care_links WHERE care_links.doctor_user_id = %(doctor_user_id_1)s::INTEGER AND care_links.patient_id = %(patient_id_1)s::INTE
```
```
Limit  (cost=8.32..8.32 rows=1 width=716) (actual time=0.022..0.023 rows=1 loops=1)
  Buffers: shared hit=4
  ->  Sort  (cost=8.32..8.32 rows=1 width=716) (actual time=0.021..0.021 rows=1 loops=1)
        Sort Key: id DESC
        Sort Method: quicksort  Memory: 25kB
        Buffers: shared hit=4
        ->  Index Scan using ix_care_links_patient_id on care_links  (cost=0.29..8.31 rows=1 width=716) (actual time=0.012..0.016 rows=1 loops=1)
              Index Cond: (patient_id = 1)
              Filter: (doctor_user_id = 2)
              Buffers: shared hit=4
Planning Time: 0.097 ms
Execution Time: 0.034 ms
```

```sql
SELECT consent_records.id, consent_records.patient_id, consent_records.purpose, consent_records.version, consent_records.status, consent_records.method, consent_records.recorded_by_user_id, consent_records.created_at FROM consent_records WHERE %(param_1)s::INTEGER = consent_records.patient_id ORDER BY consent_records.id
```
```
Sort  (cost=1.64..1.64 rows=1 width=61) (actual time=0.011..0.011 rows=1 loops=1)
  Sort Key: id
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=1
  ->  Seq Scan on consent_records  (cost=0.00..1.62 rows=1 width=61) (actual time=0.005..0.008 rows=1 loops=1)
        Filter: (1 = patient_id)
        Rows Removed by Filter: 49
        Buffers: shared hit=1
Planning Time: 0.038 ms
Execution Time: 0.017 ms
```

```sql
SELECT medical_history_entries.id, medical_history_entries.patient_id, medical_history_entries.kind, medical_history_entries.name, medical_history_entries.detail, medical_history_entries.started_on, medical_history_entries.ended_on, medical_history_entries.recorded_by_user_id, medical_history_entries.created_at, medical_history_entries.ended_by_user_id, medical_history_entries.removed_at, medical_
```
```
Sort  (cost=0.01..0.02 rows=1 width=1060) (actual time=0.003..0.003 rows=0 loops=1)
  Sort Key: started_on DESC, id DESC
  Sort Method: quicksort  Memory: 25kB
  ->  Seq Scan on medical_history_entries  (cost=0.00..0.00 rows=1 width=1060) (actual time=0.001..0.001 rows=0 loops=1)
        Filter: ((removed_at IS NULL) AND (patient_id = 1))
Planning:
  Buffers: shared hit=2
Planning Time: 0.048 ms
Execution Time: 0.010 ms
```

```sql
SELECT lab_results.id, lab_results.patient_id, lab_results.taken_on, lab_results.results, lab_results.note, lab_results.recorded_by_user_id, lab_results.created_at, lab_results.removed_at, lab_results.removed_by_user_id, lab_results.removed_reason FROM lab_results WHERE lab_results.patient_id = %(patient_id_1)s::INTEGER AND lab_results.removed_at IS NULL ORDER BY lab_results.taken_on DESC, lab_res
```
```
Sort  (cost=0.01..0.02 rows=1 width=1100) (actual time=0.002..0.003 rows=0 loops=1)
  Sort Key: taken_on DESC, id DESC
  Sort Method: quicksort  Memory: 25kB
  ->  Seq Scan on lab_results  (cost=0.00..0.00 rows=1 width=1100) (actual time=0.001..0.001 rows=0 loops=1)
        Filter: ((removed_at IS NULL) AND (patient_id = 1))
Planning:
  Buffers: shared hit=2
Planning Time: 0.041 ms
Execution Time: 0.008 ms
```

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.image_type, cases.image_sha256, cases.report_text, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.content, cases.created_at, cases.liver_confirmed, cases.visibility_state, cases.case_type, cases.review_state, cases.updated_at, cases.data_attestation, cases.expires_at, ca
```
```
Sort  (cost=383.08..383.59 rows=202 width=1021) (actual time=0.494..0.505 rows=200 loops=1)
  Sort Key: cases.created_at DESC, cases.id DESC
  Sort Method: quicksort  Memory: 135kB
  Buffers: shared hit=191
  ->  Hash Left Join  (cost=10.09..375.35 rows=202 width=1021) (actual time=0.126..0.306 rows=200 loops=1)
        Hash Cond: (cases.user_id = users_1.id)
        Buffers: shared hit=191
        ->  Index Scan using ix_cases_patient_id_created_at_id on cases  (cost=0.41..365.14 rows=202 width=413) (actual time=0.015..0.138 rows=200 loops=1)
              Index Cond: (patient_id = 1)
              Buffers: shared hit=187
        ->  Hash  (cost=6.52..6.52 rows=252 width=608) (actual time=0.105..0.105 rows=252 loops=1)
              Buckets: 1024  Batches: 1  Memory Usage: 39kB
              Buffers: shared hit=4
              ->  Seq Scan on users users_1  (cost=0.00..6.52 rows=252 width=608) (actual time=0.003..0.045 rows=252 loops=1)
                    Buffers: shared hit=4
Planning:
  Buffers: shared hit=12
Planning Time: 0.221 ms
Execution Time: 0.536 ms
```

## GET /api/cases/{id}

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.image_type, cases.image_sha256, cases.report_text, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.content, cases.created_at, cases.liver_confirmed, cases.visibility_state, cases.case_type, cases.review_state, cases.updated_at, cases.data_attestation, cases.expires_at, ca
```
```
Index Scan using cases_pkey on cases  (cost=0.29..8.31 rows=1 width=413) (actual time=0.012..0.012 rows=1 loops=1)
  Index Cond: (id = 1)
  Buffers: shared hit=3
Planning Time: 0.058 ms
Execution Time: 0.022 ms
```

```sql
SELECT ai_inferences.id, ai_inferences.case_id, ai_inferences.kind, ai_inferences.status, ai_inferences.model_name, ai_inferences.model_version, ai_inferences.artifact_checksums, ai_inferences.preprocessing_version, ai_inferences.calibration_version, ai_inferences.pipeline_versions, ai_inferences.upstream_preprocessing, ai_inferences.input_sha256, ai_inferences.input_validation, ai_inferences.runt
```
```
Sort  (cost=1.03..1.04 rows=2 width=2606) (actual time=0.008..0.008 rows=2 loops=1)
  Sort Key: created_at
  Sort Method: quicksort  Memory: 27kB
  Buffers: shared hit=1
  ->  Seq Scan on ai_inferences  (cost=0.00..1.02 rows=2 width=2606) (actual time=0.004..0.004 rows=2 loops=1)
        Filter: (1 = case_id)
        Buffers: shared hit=1
Planning Time: 0.045 ms
Execution Time: 0.017 ms
```

