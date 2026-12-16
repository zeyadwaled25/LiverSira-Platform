# Cursor vs offset pagination (Phase 5)

`backend/scripts/explain_lists.py` on PostgreSQL 16 at head (65,001 cases; the doctor has 5,000).
The page query is the last statement of each section; the COUNT(*) for `total` is the one before it
and is the same either way.

| Page query | offset | cursor |
|---|---|---|
| at 1,000 | 1.07 ms (index scan, 1,021 rows read) | 0.06 ms (index scan, 21 rows read) |
| at 4,000 | 4.48 ms (sort of 5,001 rows) | 0.09 ms (index scan, 21 rows read) |

# revision head: 65001 cases, 20050 care links; the doctor has 5000 cases
# indexes on cases/care_links: care_links_invite_token_hash_key, care_links_pkey, cases_pkey, ix_care_links_doctor_user_id, ix_care_links_patient_id, ix_cases_created_at, ix_cases_expires_at, ix_cases_patient_id_created_at_id, ix_cases_review_priority, ix_cases_user_id_created_at_id

## GET /api/cases?limit=20&offset=1000

```sql
SELECT care_links.id, care_links.patient_id, care_links.doctor_user_id, care_links.status, care_links.invite_token_hash, care_links.invite_expires_at, care_links.created_at, care_links.accepted_at, care_links.ended_at, care_links.ended_by_user_id, care_links.end_reason FROM care_links WHERE care_links.doctor_user_id = %(doctor_user_id_1)s::INTEGER AND care_links.status = %(status_1)s::VARCHAR
```
```
Index Scan using ix_care_links_doctor_user_id on care_links  (cost=0.29..10.29 rows=79 width=716) (actual time=0.010..0.018 rows=50 loops=1)
  Index Cond: (doctor_user_id = 2)
  Filter: ((status)::text = 'ACTIVE'::text)
  Buffers: shared hit=4
Planning Time: 0.049 ms
Execution Time: 0.026 ms
```

```sql
SELECT patient_profiles.id, patient_profiles.public_ref, patient_profiles.user_id, patient_profiles.display_name, patient_profiles.birth_year, patient_profiles.sex, patient_profiles.synthetic, patient_profiles.created_by_user_id, patient_profiles.created_at FROM patient_profiles WHERE patient_profiles.id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(p
```
```
Index Scan using patient_profiles_pkey on patient_profiles  (cost=0.29..159.25 rows=50 width=53) (actual time=0.011..0.034 rows=50 loops=1)
  Index Cond: (id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
  Buffers: shared hit=101
Planning Time: 0.065 ms
Execution Time: 0.042 ms
```

```sql
SELECT consent_records.patient_id, consent_records.id, consent_records.purpose, consent_records.version, consent_records.status, consent_records.method, consent_records.recorded_by_user_id, consent_records.created_at FROM consent_records WHERE consent_records.patient_id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(primary_keys_4)s::INTEGER, %(primary
```
```
Sort  (cost=2.68..2.76 rows=32 width=61) (actual time=0.025..0.027 rows=50 loops=1)
  Sort Key: id
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=1
  ->  Seq Scan on consent_records  (cost=0.12..1.88 rows=32 width=61) (actual time=0.006..0.011 rows=50 loops=1)
        Filter: (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
        Buffers: shared hit=1
Planning Time: 0.058 ms
Execution Time: 0.034 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=4100.92..4100.93 rows=1 width=8) (actual time=1.675..1.676 rows=1 loops=1)
  Buffers: shared hit=327
  ->  Bitmap Heap Scan on cases  (cost=187.53..4088.39 rows=5014 width=0) (actual time=0.236..1.440 rows=5001 loops=1)
        Recheck Cond: (user_id = 2)
        Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
        Heap Blocks: exact=290
        Buffers: shared hit=327
        ->  Bitmap Index Scan on ix_cases_user_id_created_at_id  (cost=0.00..186.15 rows=5031 width=0) (actual time=0.209..0.209 rows=5154 loops=1)
              Index Cond: (user_id = 2)
              Buffers: shared hit=37
Planning Time: 0.079 ms
Execution Time: 1.689 ms
```

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.created_at, cases.case_type, cases.review_state, cases.expires_at, cases.patient_id, cases.review_priority, users_1.id AS id_1, users_1.full_name FROM cases LEFT OUTER JOIN users AS users_1 ON users_1.id = cases.user_id WHERE case
```
```
Limit  (cost=2380.05..2430.02 rows=21 width=104) (actual time=1.031..1.052 rows=21 loops=1)
  Buffers: shared hit=1029
  ->  Nested Loop Left Join  (cost=0.54..11931.42 rows=5014 width=104) (actual time=0.020..1.020 rows=1021 loops=1)
        Buffers: shared hit=1029
        ->  Index Scan using ix_cases_user_id_created_at_id on cases  (cost=0.54..11861.59 rows=5014 width=87) (actual time=0.014..0.847 rows=1021 loops=1)
              Index Cond: (user_id = 2)
              Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
              Buffers: shared hit=1028
        ->  Materialize  (cost=0.00..7.16 rows=1 width=17) (actual time=0.000..0.000 rows=1 loops=1021)
              Buffers: shared hit=1
              ->  Seq Scan on users users_1  (cost=0.00..7.15 rows=1 width=17) (actual time=0.003..0.003 rows=1 loops=1)
                    Filter: (id = 2)
                    Rows Removed by Filter: 1
                    Buffers: shared hit=1
Planning Time: 0.169 ms
Execution Time: 1.068 ms
```

## GET /api/cases?limit=20&cursor (at 1000)

```sql
SELECT care_links.id, care_links.patient_id, care_links.doctor_user_id, care_links.status, care_links.invite_token_hash, care_links.invite_expires_at, care_links.created_at, care_links.accepted_at, care_links.ended_at, care_links.ended_by_user_id, care_links.end_reason FROM care_links WHERE care_links.doctor_user_id = %(doctor_user_id_1)s::INTEGER AND care_links.status = %(status_1)s::VARCHAR
```
```
Index Scan using ix_care_links_doctor_user_id on care_links  (cost=0.29..10.29 rows=79 width=716) (actual time=0.011..0.019 rows=50 loops=1)
  Index Cond: (doctor_user_id = 2)
  Filter: ((status)::text = 'ACTIVE'::text)
  Buffers: shared hit=4
Planning Time: 0.046 ms
Execution Time: 0.027 ms
```

```sql
SELECT patient_profiles.id, patient_profiles.public_ref, patient_profiles.user_id, patient_profiles.display_name, patient_profiles.birth_year, patient_profiles.sex, patient_profiles.synthetic, patient_profiles.created_by_user_id, patient_profiles.created_at FROM patient_profiles WHERE patient_profiles.id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(p
```
```
Index Scan using patient_profiles_pkey on patient_profiles  (cost=0.29..159.25 rows=50 width=53) (actual time=0.008..0.031 rows=50 loops=1)
  Index Cond: (id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
  Buffers: shared hit=101
Planning Time: 0.054 ms
Execution Time: 0.037 ms
```

```sql
SELECT consent_records.patient_id, consent_records.id, consent_records.purpose, consent_records.version, consent_records.status, consent_records.method, consent_records.recorded_by_user_id, consent_records.created_at FROM consent_records WHERE consent_records.patient_id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(primary_keys_4)s::INTEGER, %(primary
```
```
Sort  (cost=2.68..2.76 rows=32 width=61) (actual time=0.023..0.025 rows=50 loops=1)
  Sort Key: id
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=1
  ->  Seq Scan on consent_records  (cost=0.12..1.88 rows=32 width=61) (actual time=0.005..0.010 rows=50 loops=1)
        Filter: (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
        Buffers: shared hit=1
Planning Time: 0.082 ms
Execution Time: 0.031 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=4100.92..4100.93 rows=1 width=8) (actual time=1.405..1.406 rows=1 loops=1)
  Buffers: shared hit=327
  ->  Bitmap Heap Scan on cases  (cost=187.53..4088.39 rows=5014 width=0) (actual time=0.277..1.203 rows=5001 loops=1)
        Recheck Cond: (user_id = 2)
        Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
        Heap Blocks: exact=290
        Buffers: shared hit=327
        ->  Bitmap Index Scan on ix_cases_user_id_created_at_id  (cost=0.00..186.15 rows=5031 width=0) (actual time=0.244..0.244 rows=5154 loops=1)
              Index Cond: (user_id = 2)
              Buffers: shared hit=37
Planning Time: 0.094 ms
Execution Time: 1.419 ms
```

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.created_at, cases.case_type, cases.review_state, cases.expires_at, cases.patient_id, cases.review_priority, users_1.id AS id_1, users_1.full_name FROM cases LEFT OUTER JOIN users AS users_1 ON users_1.id = cases.user_id WHERE case
```
```
Limit  (cost=0.54..54.90 rows=21 width=104) (actual time=0.019..0.047 rows=21 loops=1)
  Buffers: shared hit=25
  ->  Nested Loop Left Join  (cost=0.54..10377.89 rows=4009 width=104) (actual time=0.018..0.045 rows=21 loops=1)
        Buffers: shared hit=25
        ->  Index Scan using ix_cases_user_id_created_at_id on cases  (cost=0.54..10320.63 rows=4009 width=87) (actual time=0.012..0.035 rows=21 loops=1)
              Index Cond: ((user_id = 2) AND (ROW(created_at, id) < ROW('2026-07-24 18:22:19.391383+00'::timestamp with time zone, 355)))
              Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
              Buffers: shared hit=24
        ->  Materialize  (cost=0.00..7.16 rows=1 width=17) (actual time=0.000..0.000 rows=1 loops=21)
              Buffers: shared hit=1
              ->  Seq Scan on users users_1  (cost=0.00..7.15 rows=1 width=17) (actual time=0.002..0.002 rows=1 loops=1)
                    Filter: (id = 2)
                    Rows Removed by Filter: 1
                    Buffers: shared hit=1
Planning Time: 0.159 ms
Execution Time: 0.063 ms
```

## GET /api/cases?limit=20&offset=4000

```sql
SELECT care_links.id, care_links.patient_id, care_links.doctor_user_id, care_links.status, care_links.invite_token_hash, care_links.invite_expires_at, care_links.created_at, care_links.accepted_at, care_links.ended_at, care_links.ended_by_user_id, care_links.end_reason FROM care_links WHERE care_links.doctor_user_id = %(doctor_user_id_1)s::INTEGER AND care_links.status = %(status_1)s::VARCHAR
```
```
Index Scan using ix_care_links_doctor_user_id on care_links  (cost=0.29..10.29 rows=79 width=716) (actual time=0.010..0.018 rows=50 loops=1)
  Index Cond: (doctor_user_id = 2)
  Filter: ((status)::text = 'ACTIVE'::text)
  Buffers: shared hit=4
Planning Time: 0.047 ms
Execution Time: 0.026 ms
```

```sql
SELECT patient_profiles.id, patient_profiles.public_ref, patient_profiles.user_id, patient_profiles.display_name, patient_profiles.birth_year, patient_profiles.sex, patient_profiles.synthetic, patient_profiles.created_by_user_id, patient_profiles.created_at FROM patient_profiles WHERE patient_profiles.id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(p
```
```
Index Scan using patient_profiles_pkey on patient_profiles  (cost=0.29..159.25 rows=50 width=53) (actual time=0.009..0.053 rows=50 loops=1)
  Index Cond: (id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
  Buffers: shared hit=101
Planning Time: 0.051 ms
Execution Time: 0.059 ms
```

```sql
SELECT consent_records.patient_id, consent_records.id, consent_records.purpose, consent_records.version, consent_records.status, consent_records.method, consent_records.recorded_by_user_id, consent_records.created_at FROM consent_records WHERE consent_records.patient_id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(primary_keys_4)s::INTEGER, %(primary
```
```
Sort  (cost=2.68..2.76 rows=32 width=61) (actual time=0.023..0.025 rows=50 loops=1)
  Sort Key: id
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=1
  ->  Seq Scan on consent_records  (cost=0.12..1.88 rows=32 width=61) (actual time=0.006..0.012 rows=50 loops=1)
        Filter: (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
        Buffers: shared hit=1
Planning Time: 0.051 ms
Execution Time: 0.031 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=4100.92..4100.93 rows=1 width=8) (actual time=1.516..1.516 rows=1 loops=1)
  Buffers: shared hit=327
  ->  Bitmap Heap Scan on cases  (cost=187.53..4088.39 rows=5014 width=0) (actual time=0.251..1.318 rows=5001 loops=1)
        Recheck Cond: (user_id = 2)
        Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
        Heap Blocks: exact=290
        Buffers: shared hit=327
        ->  Bitmap Index Scan on ix_cases_user_id_created_at_id  (cost=0.00..186.15 rows=5031 width=0) (actual time=0.225..0.225 rows=5154 loops=1)
              Index Cond: (user_id = 2)
              Buffers: shared hit=37
Planning Time: 0.075 ms
Execution Time: 1.529 ms
```

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.created_at, cases.case_type, cases.review_state, cases.expires_at, cases.patient_id, cases.review_priority, users_1.id AS id_1, users_1.full_name FROM cases LEFT OUTER JOIN users AS users_1 ON users_1.id = cases.user_id WHERE case
```
```
Limit  (cost=4476.37..4476.42 rows=21 width=104) (actual time=4.455..4.460 rows=21 loops=1)
  Buffers: shared hit=328
  ->  Sort  (cost=4466.37..4478.90 rows=5014 width=104) (actual time=3.913..4.334 rows=4021 loops=1)
        Sort Key: cases.created_at DESC, cases.id DESC
        Sort Method: quicksort  Memory: 857kB
        Buffers: shared hit=328
        ->  Nested Loop Left Join  (cost=187.53..4158.22 rows=5014 width=104) (actual time=0.227..2.129 rows=5001 loops=1)
              Buffers: shared hit=328
              ->  Bitmap Heap Scan on cases  (cost=187.53..4088.39 rows=5014 width=87) (actual time=0.221..1.308 rows=5001 loops=1)
                    Recheck Cond: (user_id = 2)
                    Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
                    Heap Blocks: exact=290
                    Buffers: shared hit=327
                    ->  Bitmap Index Scan on ix_cases_user_id_created_at_id  (cost=0.00..186.15 rows=5031 width=0) (actual time=0.196..0.197 rows=5154 loops=1)
                          Index Cond: (user_id = 2)
                          Buffers: shared hit=37
              ->  Materialize  (cost=0.00..7.16 rows=1 width=17) (actual time=0.000..0.000 rows=1 loops=5001)
                    Buffers: shared hit=1
                    ->  Seq Scan on users users_1  (cost=0.00..7.15 rows=1 width=17) (actual time=0.003..0.003 rows=1 loops=1)
                          Filter: (id = 2)
                          Rows Removed by Filter: 1
                          Buffers: shared hit=1
Planning Time: 0.145 ms
Execution Time: 4.484 ms
```

## GET /api/cases?limit=20&cursor (at 4000)

```sql
SELECT care_links.id, care_links.patient_id, care_links.doctor_user_id, care_links.status, care_links.invite_token_hash, care_links.invite_expires_at, care_links.created_at, care_links.accepted_at, care_links.ended_at, care_links.ended_by_user_id, care_links.end_reason FROM care_links WHERE care_links.doctor_user_id = %(doctor_user_id_1)s::INTEGER AND care_links.status = %(status_1)s::VARCHAR
```
```
Index Scan using ix_care_links_doctor_user_id on care_links  (cost=0.29..10.29 rows=79 width=716) (actual time=0.012..0.025 rows=50 loops=1)
  Index Cond: (doctor_user_id = 2)
  Filter: ((status)::text = 'ACTIVE'::text)
  Buffers: shared hit=4
Planning Time: 0.059 ms
Execution Time: 0.036 ms
```

```sql
SELECT patient_profiles.id, patient_profiles.public_ref, patient_profiles.user_id, patient_profiles.display_name, patient_profiles.birth_year, patient_profiles.sex, patient_profiles.synthetic, patient_profiles.created_by_user_id, patient_profiles.created_at FROM patient_profiles WHERE patient_profiles.id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(p
```
```
Index Scan using patient_profiles_pkey on patient_profiles  (cost=0.29..159.25 rows=50 width=53) (actual time=0.011..0.046 rows=50 loops=1)
  Index Cond: (id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
  Buffers: shared hit=101
Planning Time: 0.075 ms
Execution Time: 0.055 ms
```

```sql
SELECT consent_records.patient_id, consent_records.id, consent_records.purpose, consent_records.version, consent_records.status, consent_records.method, consent_records.recorded_by_user_id, consent_records.created_at FROM consent_records WHERE consent_records.patient_id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(primary_keys_4)s::INTEGER, %(primary
```
```
Sort  (cost=2.68..2.76 rows=32 width=61) (actual time=0.029..0.031 rows=50 loops=1)
  Sort Key: id
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=1
  ->  Seq Scan on consent_records  (cost=0.12..1.88 rows=32 width=61) (actual time=0.007..0.015 rows=50 loops=1)
        Filter: (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
        Buffers: shared hit=1
Planning Time: 0.084 ms
Execution Time: 0.040 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=4100.92..4100.93 rows=1 width=8) (actual time=2.049..2.050 rows=1 loops=1)
  Buffers: shared hit=327
  ->  Bitmap Heap Scan on cases  (cost=187.53..4088.39 rows=5014 width=0) (actual time=0.291..1.785 rows=5001 loops=1)
        Recheck Cond: (user_id = 2)
        Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
        Heap Blocks: exact=290
        Buffers: shared hit=327
        ->  Bitmap Index Scan on ix_cases_user_id_created_at_id  (cost=0.00..186.15 rows=5031 width=0) (actual time=0.257..0.257 rows=5154 loops=1)
              Index Cond: (user_id = 2)
              Buffers: shared hit=37
Planning Time: 0.192 ms
Execution Time: 2.069 ms
```

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.created_at, cases.case_type, cases.review_state, cases.expires_at, cases.patient_id, cases.review_priority, users_1.id AS id_1, users_1.full_name FROM cases LEFT OUTER JOIN users AS users_1 ON users_1.id = cases.user_id WHERE case
```
```
Limit  (cost=0.54..74.05 rows=21 width=104) (actual time=0.025..0.062 rows=21 loops=1)
  Buffers: shared hit=25
  ->  Nested Loop Left Join  (cost=0.54..3648.02 rows=1042 width=104) (actual time=0.024..0.059 rows=21 loops=1)
        Buffers: shared hit=25
        ->  Index Scan using ix_cases_user_id_created_at_id on cases  (cost=0.54..3627.84 rows=1042 width=87) (actual time=0.017..0.046 rows=21 loops=1)
              Index Cond: ((user_id = 2) AND (ROW(created_at, id) < ROW('2025-05-17 00:42:20.665423+00'::timestamp with time zone, 2711)))
              Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
              Buffers: shared hit=24
        ->  Materialize  (cost=0.00..7.16 rows=1 width=17) (actual time=0.000..0.000 rows=1 loops=21)
              Buffers: shared hit=1
              ->  Seq Scan on users users_1  (cost=0.00..7.15 rows=1 width=17) (actual time=0.003..0.003 rows=1 loops=1)
                    Filter: (id = 2)
                    Rows Removed by Filter: 1
                    Buffers: shared hit=1
Planning Time: 0.228 ms
Execution Time: 0.086 ms
```
