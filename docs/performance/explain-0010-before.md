# revision 0010: 65001 cases, 20050 care links; the doctor has 5000 cases
# indexes on cases/care_links: care_links_invite_token_hash_key, care_links_pkey, cases_pkey, ix_care_links_doctor_user_id, ix_care_links_patient_id, ix_cases_created_at, ix_cases_expires_at, ix_cases_patient_id, ix_cases_review_priority, ix_cases_user_id

## GET /api/cases?limit=20

```sql
SELECT care_links.id, care_links.patient_id, care_links.doctor_user_id, care_links.status, care_links.invite_token_hash, care_links.invite_expires_at, care_links.created_at, care_links.accepted_at, care_links.ended_at, care_links.ended_by_user_id, care_links.end_reason FROM care_links WHERE care_links.doctor_user_id = %(doctor_user_id_1)s::INTEGER AND care_links.status = %(status_1)s::VARCHAR
```
```
Index Scan using ix_care_links_doctor_user_id on care_links  (cost=0.29..10.29 rows=79 width=716) (actual time=0.012..0.024 rows=50 loops=1)
  Index Cond: (doctor_user_id = 2)
  Filter: ((status)::text = 'ACTIVE'::text)
  Buffers: shared hit=4
Planning Time: 0.059 ms
Execution Time: 0.037 ms
```

```sql
SELECT patient_profiles.id, patient_profiles.public_ref, patient_profiles.user_id, patient_profiles.display_name, patient_profiles.birth_year, patient_profiles.sex, patient_profiles.synthetic, patient_profiles.created_by_user_id, patient_profiles.created_at FROM patient_profiles WHERE patient_profiles.id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(p
```
```
Index Scan using patient_profiles_pkey on patient_profiles  (cost=0.29..159.25 rows=50 width=53) (actual time=0.011..0.041 rows=50 loops=1)
  Index Cond: (id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
  Buffers: shared hit=101
Planning Time: 0.079 ms
Execution Time: 0.050 ms
```

```sql
SELECT consent_records.patient_id, consent_records.id, consent_records.purpose, consent_records.version, consent_records.status, consent_records.method, consent_records.recorded_by_user_id, consent_records.created_at FROM consent_records WHERE consent_records.patient_id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(primary_keys_4)s::INTEGER, %(primary
```
```
Sort  (cost=2.68..2.76 rows=32 width=61) (actual time=0.032..0.035 rows=50 loops=1)
  Sort Key: id
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=1
  ->  Seq Scan on consent_records  (cost=0.12..1.88 rows=32 width=61) (actual time=0.008..0.017 rows=50 loops=1)
        Filter: (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
        Buffers: shared hit=1
Planning Time: 0.092 ms
Execution Time: 0.045 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=3980.47..3980.48 rows=1 width=8) (actual time=1.999..2.000 rows=1 loops=1)
  Buffers: shared hit=296
  ->  Bitmap Heap Scan on cases  (cost=66.85..3968.11 rows=4944 width=0) (actual time=0.154..1.708 rows=5001 loops=1)
        Recheck Cond: (user_id = 2)
        Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
        Heap Blocks: exact=290
        Buffers: shared hit=296
        ->  Bitmap Index Scan on ix_cases_user_id  (cost=0.00..65.49 rows=4960 width=0) (actual time=0.120..0.120 rows=5201 loops=1)
              Index Cond: (user_id = 2)
              Buffers: shared hit=6
Planning Time: 0.117 ms
Execution Time: 2.017 ms
```

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.image_type, cases.image_sha256, cases.report_text, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.content, cases.created_at, cases.liver_confirmed, cases.visibility_state, cases.case_type, cases.review_state, cases.updated_at, cases.data_attestation, cases.expires_at, ca
```
```
Limit  (cost=3.87..73.69 rows=20 width=1021) (actual time=0.527..0.531 rows=20 loops=1)
  Buffers: shared hit=292
  ->  Incremental Sort  (cost=3.87..17262.32 rows=4944 width=1021) (actual time=0.526..0.528 rows=20 loops=1)
        Sort Key: cases.created_at DESC, cases.id DESC
        Presorted Key: cases.created_at
        Full-sort Groups: 1  Sort Method: quicksort  Average Memory: 45kB  Peak Memory: 45kB
        Buffers: shared hit=292
        ->  Nested Loop Left Join  (cost=0.41..17039.84 rows=4944 width=1021) (actual time=0.023..0.492 rows=21 loops=1)
              Buffers: shared hit=292
              ->  Index Scan Backward using ix_cases_created_at on cases  (cost=0.41..16970.89 rows=4944 width=413) (actual time=0.014..0.474 rows=21 loops=1)
                    Filter: ((user_id = 2) AND ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))))
                    Rows Removed by Filter: 266
                    Buffers: shared hit=291
              ->  Materialize  (cost=0.00..7.16 rows=1 width=608) (actual time=0.000..0.000 rows=1 loops=21)
                    Buffers: shared hit=1
                    ->  Seq Scan on users users_1  (cost=0.00..7.15 rows=1 width=608) (actual time=0.004..0.005 rows=1 loops=1)
                          Filter: (id = 2)
                          Rows Removed by Filter: 1
                          Buffers: shared hit=1
Planning Time: 0.214 ms
Execution Time: 0.560 ms
```

## GET /api/cases?limit=20&offset=1000

```sql
SELECT care_links.id, care_links.patient_id, care_links.doctor_user_id, care_links.status, care_links.invite_token_hash, care_links.invite_expires_at, care_links.created_at, care_links.accepted_at, care_links.ended_at, care_links.ended_by_user_id, care_links.end_reason FROM care_links WHERE care_links.doctor_user_id = %(doctor_user_id_1)s::INTEGER AND care_links.status = %(status_1)s::VARCHAR
```
```
Index Scan using ix_care_links_doctor_user_id on care_links  (cost=0.29..10.29 rows=79 width=716) (actual time=0.014..0.026 rows=50 loops=1)
  Index Cond: (doctor_user_id = 2)
  Filter: ((status)::text = 'ACTIVE'::text)
  Buffers: shared hit=4
Planning Time: 0.109 ms
Execution Time: 0.041 ms
```

```sql
SELECT patient_profiles.id, patient_profiles.public_ref, patient_profiles.user_id, patient_profiles.display_name, patient_profiles.birth_year, patient_profiles.sex, patient_profiles.synthetic, patient_profiles.created_by_user_id, patient_profiles.created_at FROM patient_profiles WHERE patient_profiles.id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(p
```
```
Index Scan using patient_profiles_pkey on patient_profiles  (cost=0.29..159.25 rows=50 width=53) (actual time=0.009..0.048 rows=50 loops=1)
  Index Cond: (id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
  Buffers: shared hit=101
Planning Time: 0.066 ms
Execution Time: 0.066 ms
```

```sql
SELECT consent_records.patient_id, consent_records.id, consent_records.purpose, consent_records.version, consent_records.status, consent_records.method, consent_records.recorded_by_user_id, consent_records.created_at FROM consent_records WHERE consent_records.patient_id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(primary_keys_4)s::INTEGER, %(primary
```
```
Sort  (cost=2.68..2.76 rows=32 width=61) (actual time=0.026..0.028 rows=50 loops=1)
  Sort Key: id
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=1
  ->  Seq Scan on consent_records  (cost=0.12..1.88 rows=32 width=61) (actual time=0.007..0.013 rows=50 loops=1)
        Filter: (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
        Buffers: shared hit=1
Planning Time: 0.081 ms
Execution Time: 0.036 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=3980.47..3980.48 rows=1 width=8) (actual time=1.346..1.347 rows=1 loops=1)
  Buffers: shared hit=296
  ->  Bitmap Heap Scan on cases  (cost=66.85..3968.11 rows=4944 width=0) (actual time=0.128..1.146 rows=5001 loops=1)
        Recheck Cond: (user_id = 2)
        Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
        Heap Blocks: exact=290
        Buffers: shared hit=296
        ->  Bitmap Index Scan on ix_cases_user_id  (cost=0.00..65.49 rows=4960 width=0) (actual time=0.101..0.101 rows=5201 loops=1)
              Index Cond: (user_id = 2)
              Buffers: shared hit=6
Planning Time: 0.089 ms
Execution Time: 1.360 ms
```

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.image_type, cases.image_sha256, cases.report_text, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.content, cases.created_at, cases.liver_confirmed, cases.visibility_state, cases.case_type, cases.review_state, cases.updated_at, cases.data_attestation, cases.expires_at, ca
```
```
Limit  (cost=3494.66..3564.47 rows=20 width=1021) (actual time=13.732..13.736 rows=20 loops=1)
  Buffers: shared hit=13351
  ->  Incremental Sort  (cost=3.87..17262.32 rows=4944 width=1021) (actual time=0.537..13.699 rows=1020 loops=1)
        Sort Key: cases.created_at DESC, cases.id DESC
        Presorted Key: cases.created_at
        Full-sort Groups: 32  Sort Method: quicksort  Average Memory: 57kB  Peak Memory: 57kB
        Buffers: shared hit=13351
        ->  Nested Loop Left Join  (cost=0.41..17039.84 rows=4944 width=1021) (actual time=0.016..12.884 rows=1021 loops=1)
              Buffers: shared hit=13351
              ->  Index Scan Backward using ix_cases_created_at on cases  (cost=0.41..16970.89 rows=4944 width=413) (actual time=0.009..12.584 rows=1021 loops=1)
                    Filter: ((user_id = 2) AND ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))))
                    Rows Removed by Filter: 12239
                    Buffers: shared hit=13350
              ->  Materialize  (cost=0.00..7.16 rows=1 width=608) (actual time=0.000..0.000 rows=1 loops=1021)
                    Buffers: shared hit=1
                    ->  Seq Scan on users users_1  (cost=0.00..7.15 rows=1 width=608) (actual time=0.003..0.003 rows=1 loops=1)
                          Filter: (id = 2)
                          Rows Removed by Filter: 1
                          Buffers: shared hit=1
Planning Time: 0.157 ms
Execution Time: 13.761 ms
```

## GET /api/cases?review=pending&days=30

```sql
SELECT care_links.id, care_links.patient_id, care_links.doctor_user_id, care_links.status, care_links.invite_token_hash, care_links.invite_expires_at, care_links.created_at, care_links.accepted_at, care_links.ended_at, care_links.ended_by_user_id, care_links.end_reason FROM care_links WHERE care_links.doctor_user_id = %(doctor_user_id_1)s::INTEGER AND care_links.status = %(status_1)s::VARCHAR
```
```
Index Scan using ix_care_links_doctor_user_id on care_links  (cost=0.29..10.29 rows=79 width=716) (actual time=0.016..0.029 rows=50 loops=1)
  Index Cond: (doctor_user_id = 2)
  Filter: ((status)::text = 'ACTIVE'::text)
  Buffers: shared hit=4
Planning Time: 0.101 ms
Execution Time: 0.042 ms
```

```sql
SELECT patient_profiles.id, patient_profiles.public_ref, patient_profiles.user_id, patient_profiles.display_name, patient_profiles.birth_year, patient_profiles.sex, patient_profiles.synthetic, patient_profiles.created_by_user_id, patient_profiles.created_at FROM patient_profiles WHERE patient_profiles.id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(p
```
```
Index Scan using patient_profiles_pkey on patient_profiles  (cost=0.29..159.25 rows=50 width=53) (actual time=0.015..0.048 rows=50 loops=1)
  Index Cond: (id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
  Buffers: shared hit=101
Planning Time: 0.085 ms
Execution Time: 0.057 ms
```

```sql
SELECT consent_records.patient_id, consent_records.id, consent_records.purpose, consent_records.version, consent_records.status, consent_records.method, consent_records.recorded_by_user_id, consent_records.created_at FROM consent_records WHERE consent_records.patient_id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(primary_keys_4)s::INTEGER, %(primary
```
```
Sort  (cost=2.68..2.76 rows=32 width=61) (actual time=0.036..0.038 rows=50 loops=1)
  Sort Key: id
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=1
  ->  Seq Scan on consent_records  (cost=0.12..1.88 rows=32 width=61) (actual time=0.009..0.020 rows=50 loops=1)
        Filter: (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
        Buffers: shared hit=1
Planning Time: 0.078 ms
Execution Time: 0.048 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=760.02..760.03 rows=1 width=8) (actual time=0.707..0.708 rows=1 loops=1)
  Buffers: shared hit=167
  ->  Bitmap Heap Scan on cases  (cost=125.40..759.75 rows=110 width=0) (actual time=0.432..0.696 rows=114 loops=1)
        Recheck Cond: ((created_at >= '2026-11-16 18:41:36.78444+00'::timestamp with time zone) AND (user_id = 2))
        Filter: (((review_state)::text = 'NOT_STARTED'::text) AND ((image_status)::text = 'ok'::text) AND ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))))
        Rows Removed by Filter: 97
        Heap Blocks: exact=150
        Buffers: shared hit=167
        ->  BitmapAnd  (cost=125.28..125.28 rows=195 width=0) (actual time=0.408..0.408 rows=0 loops=1)
              Buffers: shared hit=17
              ->  Bitmap Index Scan on ix_cases_created_at  (cost=0.00..59.48 rows=2559 width=0) (actual time=0.244..0.244 rows=2651 loops=1)
                    Index Cond: (created_at >= '2026-11-16 18:41:36.78444+00'::timestamp with time zone)
                    Buffers: shared hit=11
              ->  Bitmap Index Scan on ix_cases_user_id  (cost=0.00..65.49 rows=4960 width=0) (actual time=0.092..0.093 rows=5201 loops=1)
                    Index Cond: (user_id = 2)
                    Buffers: shared hit=6
Planning Time: 0.157 ms
Execution Time: 0.763 ms
```

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.image_type, cases.image_sha256, cases.report_text, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.content, cases.created_at, cases.liver_confirmed, cases.visibility_state, cases.case_type, cases.review_state, cases.updated_at, cases.data_attestation, cases.expires_at, ca
```
```
Limit  (cost=771.20..771.25 rows=20 width=1021) (actual time=0.959..0.966 rows=20 loops=1)
  Buffers: shared hit=168
  ->  Sort  (cost=771.20..771.47 rows=110 width=1021) (actual time=0.958..0.960 rows=20 loops=1)
        Sort Key: cases.created_at DESC, cases.id DESC
        Sort Method: top-N heapsort  Memory: 59kB
        Buffers: shared hit=168
        ->  Nested Loop Left Join  (cost=125.40..768.27 rows=110 width=1021) (actual time=0.509..0.848 rows=114 loops=1)
              Buffers: shared hit=168
              ->  Bitmap Heap Scan on cases  (cost=125.40..759.75 rows=110 width=413) (actual time=0.498..0.796 rows=114 loops=1)
                    Recheck Cond: ((created_at >= '2026-11-16 18:41:36.78444+00'::timestamp with time zone) AND (user_id = 2))
                    Filter: (((review_state)::text = 'NOT_STARTED'::text) AND ((image_status)::text = 'ok'::text) AND ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))))
                    Rows Removed by Filter: 97
                    Heap Blocks: exact=150
                    Buffers: shared hit=167
                    ->  BitmapAnd  (cost=125.28..125.28 rows=195 width=0) (actual time=0.474..0.475 rows=0 loops=1)
                          Buffers: shared hit=17
                          ->  Bitmap Index Scan on ix_cases_created_at  (cost=0.00..59.48 rows=2559 width=0) (actual time=0.287..0.287 rows=2651 loops=1)
                                Index Cond: (created_at >= '2026-11-16 18:41:36.78444+00'::timestamp with time zone)
                                Buffers: shared hit=11
                          ->  Bitmap Index Scan on ix_cases_user_id  (cost=0.00..65.49 rows=4960 width=0) (actual time=0.093..0.093 rows=5201 loops=1)
                                Index Cond: (user_id = 2)
                                Buffers: shared hit=6
              ->  Materialize  (cost=0.00..7.16 rows=1 width=608) (actual time=0.000..0.000 rows=1 loops=114)
                    Buffers: shared hit=1
                    ->  Seq Scan on users users_1  (cost=0.00..7.15 rows=1 width=608) (actual time=0.005..0.005 rows=1 loops=1)
                          Filter: (id = 2)
                          Rows Removed by Filter: 1
                          Buffers: shared hit=1
Planning Time: 0.243 ms
Execution Time: 0.997 ms
```

## GET /api/cases?patient_id

```sql
SELECT care_links.id, care_links.patient_id, care_links.doctor_user_id, care_links.status, care_links.invite_token_hash, care_links.invite_expires_at, care_links.created_at, care_links.accepted_at, care_links.ended_at, care_links.ended_by_user_id, care_links.end_reason FROM care_links WHERE care_links.doctor_user_id = %(doctor_user_id_1)s::INTEGER AND care_links.status = %(status_1)s::VARCHAR
```
```
Index Scan using ix_care_links_doctor_user_id on care_links  (cost=0.29..10.29 rows=79 width=716) (actual time=0.012..0.025 rows=50 loops=1)
  Index Cond: (doctor_user_id = 2)
  Filter: ((status)::text = 'ACTIVE'::text)
  Buffers: shared hit=4
Planning Time: 0.061 ms
Execution Time: 0.036 ms
```

```sql
SELECT patient_profiles.id, patient_profiles.public_ref, patient_profiles.user_id, patient_profiles.display_name, patient_profiles.birth_year, patient_profiles.sex, patient_profiles.synthetic, patient_profiles.created_by_user_id, patient_profiles.created_at FROM patient_profiles WHERE patient_profiles.id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(p
```
```
Index Scan using patient_profiles_pkey on patient_profiles  (cost=0.29..159.25 rows=50 width=53) (actual time=0.013..0.049 rows=50 loops=1)
  Index Cond: (id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
  Buffers: shared hit=101
Planning Time: 0.085 ms
Execution Time: 0.058 ms
```

```sql
SELECT consent_records.patient_id, consent_records.id, consent_records.purpose, consent_records.version, consent_records.status, consent_records.method, consent_records.recorded_by_user_id, consent_records.created_at FROM consent_records WHERE consent_records.patient_id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(primary_keys_4)s::INTEGER, %(primary
```
```
Sort  (cost=2.68..2.76 rows=32 width=61) (actual time=0.034..0.037 rows=50 loops=1)
  Sort Key: id
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=1
  ->  Seq Scan on consent_records  (cost=0.12..1.88 rows=32 width=61) (actual time=0.008..0.019 rows=50 loops=1)
        Filter: (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
        Buffers: shared hit=1
Planning Time: 0.088 ms
Execution Time: 0.047 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.patient_id = %(patient_id_1)s::INTEGER AND cases.patient_id = %(patient_id_2)s::INTEGER
```
```
Aggregate  (cost=12.33..12.34 rows=1 width=8) (actual time=0.040..0.041 rows=1 loops=1)
  Buffers: shared hit=3
  ->  Index Only Scan using ix_cases_patient_id on cases  (cost=0.29..11.82 rows=202 width=0) (actual time=0.015..0.027 rows=200 loops=1)
        Index Cond: (patient_id = 1)
        Heap Fetches: 0
        Buffers: shared hit=3
Planning Time: 0.055 ms
Execution Time: 0.052 ms
```

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.image_type, cases.image_sha256, cases.report_text, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.content, cases.created_at, cases.liver_confirmed, cases.visibility_state, cases.case_type, cases.review_state, cases.updated_at, cases.data_attestation, cases.expires_at, ca
```
```
Limit  (cost=38.41..38.46 rows=20 width=1021) (actual time=0.378..0.381 rows=20 loops=1)
  Buffers: shared hit=18
  ->  Sort  (cost=38.41..38.92 rows=202 width=1021) (actual time=0.377..0.379 rows=20 loops=1)
        Sort Key: cases.created_at DESC, cases.id DESC
        Sort Method: top-N heapsort  Memory: 58kB
        Buffers: shared hit=18
        ->  Hash Left Join  (cost=9.96..33.04 rows=202 width=1021) (actual time=0.109..0.244 rows=200 loops=1)
              Hash Cond: (cases.user_id = users_1.id)
              Buffers: shared hit=18
              ->  Index Scan using ix_cases_patient_id on cases  (cost=0.29..22.82 rows=202 width=413) (actual time=0.010..0.096 rows=200 loops=1)
                    Index Cond: (patient_id = 1)
                    Buffers: shared hit=14
              ->  Hash  (cost=6.52..6.52 rows=252 width=608) (actual time=0.093..0.094 rows=252 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 39kB
                    Buffers: shared hit=4
                    ->  Seq Scan on users users_1  (cost=0.00..6.52 rows=252 width=608) (actual time=0.003..0.042 rows=252 loops=1)
                          Buffers: shared hit=4
Planning:
  Buffers: shared hit=10
Planning Time: 0.212 ms
Execution Time: 0.407 ms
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
Planning Time: 0.056 ms
Execution Time: 0.034 ms
```

```sql
SELECT patient_profiles.id, patient_profiles.public_ref, patient_profiles.user_id, patient_profiles.display_name, patient_profiles.birth_year, patient_profiles.sex, patient_profiles.synthetic, patient_profiles.created_by_user_id, patient_profiles.created_at FROM patient_profiles WHERE patient_profiles.id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(p
```
```
Index Scan using patient_profiles_pkey on patient_profiles  (cost=0.29..159.25 rows=50 width=53) (actual time=0.012..0.044 rows=50 loops=1)
  Index Cond: (id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
  Buffers: shared hit=101
Planning Time: 0.079 ms
Execution Time: 0.053 ms
```

```sql
SELECT consent_records.patient_id, consent_records.id, consent_records.purpose, consent_records.version, consent_records.status, consent_records.method, consent_records.recorded_by_user_id, consent_records.created_at FROM consent_records WHERE consent_records.patient_id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(primary_keys_4)s::INTEGER, %(primary
```
```
Sort  (cost=2.68..2.76 rows=32 width=61) (actual time=0.026..0.028 rows=50 loops=1)
  Sort Key: id
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=1
  ->  Seq Scan on consent_records  (cost=0.12..1.88 rows=32 width=61) (actual time=0.007..0.012 rows=50 loops=1)
        Filter: (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
        Buffers: shared hit=1
Planning Time: 0.063 ms
Execution Time: 0.037 ms
```

```sql
SELECT care_links.id, care_links.patient_id, care_links.doctor_user_id, care_links.status, care_links.invite_token_hash, care_links.invite_expires_at, care_links.created_at, care_links.accepted_at, care_links.ended_at, care_links.ended_by_user_id, care_links.end_reason FROM care_links WHERE care_links.doctor_user_id = %(doctor_user_id_1)s::INTEGER AND care_links.status = %(status_1)s::VARCHAR
```
```
Index Scan using ix_care_links_doctor_user_id on care_links  (cost=0.29..10.29 rows=1 width=716) (actual time=0.015..0.015 rows=0 loops=1)
  Index Cond: (doctor_user_id = 2)
  Filter: ((status)::text = 'INVITED'::text)
  Rows Removed by Filter: 50
  Buffers: shared hit=4
Planning Time: 0.037 ms
Execution Time: 0.020 ms
```

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.image_type, cases.image_sha256, cases.report_text, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.content, cases.created_at, cases.liver_confirmed, cases.visibility_state, cases.case_type, cases.review_state, cases.updated_at, cases.data_attestation, cases.expires_at, ca
```
```
Limit  (cost=3.87..24.82 rows=6 width=1021) (actual time=0.323..0.325 rows=6 loops=1)
  Buffers: shared hit=164
  ->  Incremental Sort  (cost=3.87..17262.32 rows=4944 width=1021) (actual time=0.322..0.323 rows=6 loops=1)
        Sort Key: cases.created_at DESC, cases.id DESC
        Presorted Key: cases.created_at
        Full-sort Groups: 1  Sort Method: quicksort  Average Memory: 31kB  Peak Memory: 31kB
        Buffers: shared hit=164
        ->  Nested Loop Left Join  (cost=0.41..17039.84 rows=4944 width=1021) (actual time=0.015..0.308 rows=7 loops=1)
              Buffers: shared hit=164
              ->  Index Scan Backward using ix_cases_created_at on cases  (cost=0.41..16970.89 rows=4944 width=413) (actual time=0.008..0.298 rows=7 loops=1)
                    Filter: ((user_id = 2) AND ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))))
                    Rows Removed by Filter: 152
                    Buffers: shared hit=163
              ->  Materialize  (cost=0.00..7.16 rows=1 width=608) (actual time=0.001..0.001 rows=1 loops=7)
                    Buffers: shared hit=1
                    ->  Seq Scan on users users_1  (cost=0.00..7.15 rows=1 width=608) (actual time=0.003..0.003 rows=1 loops=1)
                          Filter: (id = 2)
                          Rows Removed by Filter: 1
                          Buffers: shared hit=1
Planning Time: 0.145 ms
Execution Time: 0.342 ms
```

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.image_type, cases.image_sha256, cases.report_text, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.content, cases.created_at, cases.liver_confirmed, cases.visibility_state, cases.case_type, cases.review_state, cases.updated_at, cases.data_attestation, cases.expires_at, ca
```
```
Limit  (cost=3951.71..3951.72 rows=5 width=1025) (actual time=3.098..3.101 rows=5 loops=1)
  Buffers: shared hit=325
  ->  Sort  (cost=3951.71..3955.39 rows=1474 width=1025) (actual time=3.097..3.099 rows=5 loops=1)
        Sort Key: (CASE WHEN (cases.review_priority IS NULL) THEN 1 ELSE 0 END), cases.review_priority, cases.created_at DESC, cases.id DESC
        Sort Method: top-N heapsort  Memory: 32kB
        Buffers: shared hit=325
        ->  Nested Loop Left Join  (cost=422.03..3927.23 rows=1474 width=1025) (actual time=0.927..2.032 rows=1492 loops=1)
              Buffers: shared hit=325
              ->  Bitmap Heap Scan on cases  (cost=422.03..3901.65 rows=1474 width=413) (actual time=0.915..1.708 rows=1492 loops=1)
                    Recheck Cond: ((user_id = 2) AND (review_priority IS NOT NULL))
                    Filter: (((review_state)::text = 'NOT_STARTED'::text) AND ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))))
                    Rows Removed by Filter: 989
                    Heap Blocks: exact=290
                    Buffers: shared hit=324
                    ->  BitmapAnd  (cost=421.90..421.90 rows=2474 width=0) (actual time=0.881..0.881 rows=0 loops=1)
                          Buffers: shared hit=34
                          ->  Bitmap Index Scan on ix_cases_user_id  (cost=0.00..65.49 rows=4960 width=0) (actual time=0.078..0.078 rows=5201 loops=1)
                                Index Cond: (user_id = 2)
                                Buffers: shared hit=6
                          ->  Bitmap Index Scan on ix_cases_review_priority  (cost=0.00..355.43 rows=32418 width=0) (actual time=0.795..0.795 rows=32468 loops=1)
                                Index Cond: (review_priority IS NOT NULL)
                                Buffers: shared hit=28
              ->  Materialize  (cost=0.00..7.16 rows=1 width=608) (actual time=0.000..0.000 rows=1 loops=1492)
                    Buffers: shared hit=1
                    ->  Seq Scan on users users_1  (cost=0.00..7.15 rows=1 width=608) (actual time=0.006..0.006 rows=1 loops=1)
                          Filter: (id = 2)
                          Rows Removed by Filter: 1
                          Buffers: shared hit=1
Planning Time: 0.168 ms
Execution Time: 3.135 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=3980.47..3980.48 rows=1 width=8) (actual time=1.793..1.794 rows=1 loops=1)
  Buffers: shared hit=296
  ->  Bitmap Heap Scan on cases  (cost=66.85..3968.11 rows=4944 width=0) (actual time=0.129..1.524 rows=5001 loops=1)
        Recheck Cond: (user_id = 2)
        Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
        Heap Blocks: exact=290
        Buffers: shared hit=296
        ->  Bitmap Index Scan on ix_cases_user_id  (cost=0.00..65.49 rows=4960 width=0) (actual time=0.097..0.098 rows=5201 loops=1)
              Index Cond: (user_id = 2)
              Buffers: shared hit=6
Planning Time: 0.112 ms
Execution Time: 1.812 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=234.08..234.09 rows=1 width=8) (actual time=0.290..0.291 rows=1 loops=1)
  Buffers: shared hit=46
  ->  Bitmap Heap Scan on cases  (cost=82.24..233.98 rows=41 width=0) (actual time=0.239..0.285 rows=44 loops=1)
        Recheck Cond: ((created_at >= '2026-12-09 18:41:36.851616+00'::timestamp with time zone) AND (user_id = 2))
        Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
        Heap Blocks: exact=36
        Buffers: shared hit=46
        ->  BitmapAnd  (cost=82.12..82.12 rows=41 width=0) (actual time=0.229..0.230 rows=0 loops=1)
              Buffers: shared hit=10
              ->  Bitmap Index Scan on ix_cases_created_at  (cost=0.00..16.35 rows=542 width=0) (actual time=0.111..0.111 rows=561 loops=1)
                    Index Cond: (created_at >= '2026-12-09 18:41:36.851616+00'::timestamp with time zone)
                    Buffers: shared hit=4
              ->  Bitmap Index Scan on ix_cases_user_id  (cost=0.00..65.49 rows=4960 width=0) (actual time=0.096..0.096 rows=5201 loops=1)
                    Index Cond: (user_id = 2)
                    Buffers: shared hit=6
Planning:
  Buffers: shared hit=3
Planning Time: 0.150 ms
Execution Time: 0.306 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=3902.12..3902.13 rows=1 width=8) (actual time=2.541..2.543 rows=1 loops=1)
  Buffers: shared hit=324
  ->  Bitmap Heap Scan on cases  (cost=422.52..3895.96 rows=2466 width=0) (actual time=1.289..2.359 rows=2481 loops=1)
        Recheck Cond: ((user_id = 2) AND (review_priority IS NOT NULL))
        Filter: ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[])))
        Heap Blocks: exact=290
        Buffers: shared hit=324
        ->  BitmapAnd  (cost=422.40..422.40 rows=2474 width=0) (actual time=1.255..1.256 rows=0 loops=1)
              Buffers: shared hit=34
              ->  Bitmap Index Scan on ix_cases_user_id  (cost=0.00..65.49 rows=4960 width=0) (actual time=0.108..0.108 rows=5201 loops=1)
                    Index Cond: (user_id = 2)
                    Buffers: shared hit=6
              ->  Bitmap Index Scan on ix_cases_review_priority  (cost=0.00..355.43 rows=32418 width=0) (actual time=1.138..1.138 rows=32468 loops=1)
                    Index Cond: (review_priority IS NOT NULL)
                    Buffers: shared hit=28
Planning Time: 0.125 ms
Execution Time: 2.560 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=2168.05..2168.06 rows=1 width=8) (actual time=1.173..1.174 rows=1 loops=1)
  Buffers: shared hit=292
  ->  Bitmap Heap Scan on cases  (cost=187.62..2166.82 rows=492 width=0) (actual time=0.657..1.137 rows=514 loops=1)
        Recheck Cond: ((user_id = 2) AND (review_priority = 1))
        Filter: (((review_state)::text = 'NOT_STARTED'::text) AND ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))))
        Rows Removed by Filter: 316
        Heap Blocks: exact=276
        Buffers: shared hit=292
        ->  BitmapAnd  (cost=187.49..187.49 rows=826 width=0) (actual time=0.623..0.624 rows=0 loops=1)
              Buffers: shared hit=16
              ->  Bitmap Index Scan on ix_cases_user_id  (cost=0.00..65.49 rows=4960 width=0) (actual time=0.114..0.115 rows=5201 loops=1)
                    Index Cond: (user_id = 2)
                    Buffers: shared hit=6
              ->  Bitmap Index Scan on ix_cases_review_priority  (cost=0.00..121.51 rows=10829 width=0) (actual time=0.495..0.495 rows=10813 loops=1)
                    Index Cond: (review_priority = 1)
                    Buffers: shared hit=10
Planning Time: 0.140 ms
Execution Time: 1.192 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=3999.39..3999.40 rows=1 width=8) (actual time=1.684..1.685 rows=1 loops=1)
  Buffers: shared hit=296
  ->  Bitmap Heap Scan on cases  (cost=66.32..3992.38 rows=2803 width=0) (actual time=0.152..1.522 rows=2882 loops=1)
        Recheck Cond: (user_id = 2)
        Filter: (((review_state)::text = 'NOT_STARTED'::text) AND ((image_status)::text = 'ok'::text) AND ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))))
        Rows Removed by Filter: 2119
        Heap Blocks: exact=290
        Buffers: shared hit=296
        ->  Bitmap Index Scan on ix_cases_user_id  (cost=0.00..65.49 rows=4960 width=0) (actual time=0.118..0.118 rows=5201 loops=1)
              Index Cond: (user_id = 2)
              Buffers: shared hit=6
Planning Time: 0.118 ms
Execution Time: 1.708 ms
```

```sql
SELECT count(*) AS count_1 FROM cases WHERE cases.user_id = %(user_id_1)s::INTEGER AND (cases.patient_id IS NULL OR cases.patient_id IN (%(patient_id_1_1)s::INTEGER, %(patient_id_1_2)s::INTEGER, %(patient_id_1_3)s::INTEGER, %(patient_id_1_4)s::INTEGER, %(patient_id_1_5)s::INTEGER, %(patient_id_1_6)s::INTEGER, %(patient_id_1_7)s::INTEGER, %(patient_id_1_8)s::INTEGER, %(patient_id_1_9)s::INTEGER, %(
```
```
Aggregate  (cost=24.50..24.51 rows=1 width=8) (actual time=0.106..0.107 rows=1 loops=1)
  Buffers: shared hit=14
  ->  Index Scan using ix_cases_patient_id on cases  (cost=0.41..24.46 rows=15 width=0) (actual time=0.017..0.092 rows=200 loops=1)
        Index Cond: (patient_id IS NOT NULL)
        Filter: ((user_id = 2) AND ((patient_id IS NULL) OR (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))))
        Buffers: shared hit=14
Planning Time: 0.120 ms
Execution Time: 0.119 ms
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
  ->  Index Scan using ix_care_links_doctor_user_id on care_links  (cost=0.29..10.04 rows=100 width=716) (actual time=0.012..0.022 rows=50 loops=1)
        Index Cond: (doctor_user_id = 2)
        Buffers: shared hit=4
Planning Time: 0.052 ms
Execution Time: 0.046 ms
```

```sql
SELECT patient_profiles.id, patient_profiles.public_ref, patient_profiles.user_id, patient_profiles.display_name, patient_profiles.birth_year, patient_profiles.sex, patient_profiles.synthetic, patient_profiles.created_by_user_id, patient_profiles.created_at FROM patient_profiles WHERE patient_profiles.id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(p
```
```
Index Scan using patient_profiles_pkey on patient_profiles  (cost=0.29..159.25 rows=50 width=53) (actual time=0.015..0.050 rows=50 loops=1)
  Index Cond: (id = ANY ('{50,49,48,47,46,45,44,43,42,41,40,39,38,37,36,35,34,33,32,31,30,29,28,27,26,25,24,23,22,21,20,19,18,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2,1}'::integer[]))
  Buffers: shared hit=101
Planning Time: 0.071 ms
Execution Time: 0.058 ms
```

```sql
SELECT consent_records.patient_id, consent_records.id, consent_records.purpose, consent_records.version, consent_records.status, consent_records.method, consent_records.recorded_by_user_id, consent_records.created_at FROM consent_records WHERE consent_records.patient_id IN (%(primary_keys_1)s::INTEGER, %(primary_keys_2)s::INTEGER, %(primary_keys_3)s::INTEGER, %(primary_keys_4)s::INTEGER, %(primary
```
```
Sort  (cost=2.68..2.76 rows=32 width=61) (actual time=0.030..0.033 rows=50 loops=1)
  Sort Key: id
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=1
  ->  Seq Scan on consent_records  (cost=0.12..1.88 rows=32 width=61) (actual time=0.007..0.016 rows=50 loops=1)
        Filter: (patient_id = ANY ('{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50}'::integer[]))
        Buffers: shared hit=1
Planning Time: 0.074 ms
Execution Time: 0.043 ms
```

## GET /api/patients/{id}/record

```sql
SELECT patient_profiles.id, patient_profiles.public_ref, patient_profiles.user_id, patient_profiles.display_name, patient_profiles.birth_year, patient_profiles.sex, patient_profiles.synthetic, patient_profiles.created_by_user_id, patient_profiles.created_at FROM patient_profiles WHERE patient_profiles.id = %(pk_1)s::INTEGER
```
```
Index Scan using patient_profiles_pkey on patient_profiles  (cost=0.29..8.30 rows=1 width=53) (actual time=0.013..0.015 rows=1 loops=1)
  Index Cond: (id = 1)
  Buffers: shared hit=3
Planning Time: 0.077 ms
Execution Time: 0.025 ms
```

```sql
SELECT care_links.id, care_links.patient_id, care_links.doctor_user_id, care_links.status, care_links.invite_token_hash, care_links.invite_expires_at, care_links.created_at, care_links.accepted_at, care_links.ended_at, care_links.ended_by_user_id, care_links.end_reason FROM care_links WHERE care_links.doctor_user_id = %(doctor_user_id_1)s::INTEGER AND care_links.patient_id = %(patient_id_1)s::INTE
```
```
Limit  (cost=8.32..8.32 rows=1 width=716) (actual time=0.021..0.021 rows=1 loops=1)
  Buffers: shared hit=4
  ->  Sort  (cost=8.32..8.32 rows=1 width=716) (actual time=0.020..0.020 rows=1 loops=1)
        Sort Key: id DESC
        Sort Method: quicksort  Memory: 25kB
        Buffers: shared hit=4
        ->  Index Scan using ix_care_links_patient_id on care_links  (cost=0.29..8.31 rows=1 width=716) (actual time=0.011..0.014 rows=1 loops=1)
              Index Cond: (patient_id = 1)
              Filter: (doctor_user_id = 2)
              Buffers: shared hit=4
Planning Time: 0.069 ms
Execution Time: 0.031 ms
```

```sql
SELECT consent_records.id, consent_records.patient_id, consent_records.purpose, consent_records.version, consent_records.status, consent_records.method, consent_records.recorded_by_user_id, consent_records.created_at FROM consent_records WHERE %(param_1)s::INTEGER = consent_records.patient_id ORDER BY consent_records.id
```
```
Sort  (cost=1.64..1.64 rows=1 width=61) (actual time=0.036..0.036 rows=1 loops=1)
  Sort Key: id
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=1
  ->  Seq Scan on consent_records  (cost=0.00..1.62 rows=1 width=61) (actual time=0.005..0.008 rows=1 loops=1)
        Filter: (1 = patient_id)
        Rows Removed by Filter: 49
        Buffers: shared hit=1
Planning Time: 0.037 ms
Execution Time: 0.041 ms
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
Planning Time: 0.042 ms
Execution Time: 0.009 ms
```

```sql
SELECT lab_results.id, lab_results.patient_id, lab_results.taken_on, lab_results.results, lab_results.note, lab_results.recorded_by_user_id, lab_results.created_at, lab_results.removed_at, lab_results.removed_by_user_id, lab_results.removed_reason FROM lab_results WHERE lab_results.patient_id = %(patient_id_1)s::INTEGER AND lab_results.removed_at IS NULL ORDER BY lab_results.taken_on DESC, lab_res
```
```
Sort  (cost=0.01..0.02 rows=1 width=1100) (actual time=0.002..0.002 rows=0 loops=1)
  Sort Key: taken_on DESC, id DESC
  Sort Method: quicksort  Memory: 25kB
  ->  Seq Scan on lab_results  (cost=0.00..0.00 rows=1 width=1100) (actual time=0.001..0.001 rows=0 loops=1)
        Filter: ((removed_at IS NULL) AND (patient_id = 1))
Planning:
  Buffers: shared hit=2
Planning Time: 0.037 ms
Execution Time: 0.008 ms
```

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.image_type, cases.image_sha256, cases.report_text, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.content, cases.created_at, cases.liver_confirmed, cases.visibility_state, cases.case_type, cases.review_state, cases.updated_at, cases.data_attestation, cases.expires_at, ca
```
```
Sort  (cost=40.77..41.28 rows=202 width=1021) (actual time=0.419..0.432 rows=200 loops=1)
  Sort Key: cases.created_at DESC, cases.id DESC
  Sort Method: quicksort  Memory: 135kB
  Buffers: shared hit=18
  ->  Hash Left Join  (cost=9.96..33.04 rows=202 width=1021) (actual time=0.114..0.232 rows=200 loops=1)
        Hash Cond: (cases.user_id = users_1.id)
        Buffers: shared hit=18
        ->  Index Scan using ix_cases_patient_id on cases  (cost=0.29..22.82 rows=202 width=413) (actual time=0.009..0.076 rows=200 loops=1)
              Index Cond: (patient_id = 1)
              Buffers: shared hit=14
        ->  Hash  (cost=6.52..6.52 rows=252 width=608) (actual time=0.099..0.099 rows=252 loops=1)
              Buckets: 1024  Batches: 1  Memory Usage: 39kB
              Buffers: shared hit=4
              ->  Seq Scan on users users_1  (cost=0.00..6.52 rows=252 width=608) (actual time=0.003..0.039 rows=252 loops=1)
                    Buffers: shared hit=4
Planning:
  Buffers: shared hit=10
Planning Time: 0.189 ms
Execution Time: 0.462 ms
```

## GET /api/cases/{id}

```sql
SELECT cases.id, cases.user_id, cases.image_name, cases.image_type, cases.image_sha256, cases.report_text, cases.same_exam, cases.image_label, cases.image_status, cases.report_status, cases.flag_count, cases.flag_fields, cases.content, cases.created_at, cases.liver_confirmed, cases.visibility_state, cases.case_type, cases.review_state, cases.updated_at, cases.data_attestation, cases.expires_at, ca
```
```
Index Scan using cases_pkey on cases  (cost=0.29..8.31 rows=1 width=413) (actual time=0.012..0.013 rows=1 loops=1)
  Index Cond: (id = 1)
  Buffers: shared hit=3
Planning Time: 0.053 ms
Execution Time: 0.023 ms
```

```sql
SELECT ai_inferences.id, ai_inferences.case_id, ai_inferences.kind, ai_inferences.status, ai_inferences.model_name, ai_inferences.model_version, ai_inferences.artifact_checksums, ai_inferences.preprocessing_version, ai_inferences.calibration_version, ai_inferences.pipeline_versions, ai_inferences.upstream_preprocessing, ai_inferences.input_sha256, ai_inferences.input_validation, ai_inferences.runt
```
```
Sort  (cost=1.03..1.04 rows=2 width=2606) (actual time=0.009..0.009 rows=2 loops=1)
  Sort Key: created_at
  Sort Method: quicksort  Memory: 27kB
  Buffers: shared hit=1
  ->  Seq Scan on ai_inferences  (cost=0.00..1.02 rows=2 width=2606) (actual time=0.004..0.005 rows=2 loops=1)
        Filter: (1 = case_id)
        Buffers: shared hit=1
Planning Time: 0.050 ms
Execution Time: 0.017 ms
```

