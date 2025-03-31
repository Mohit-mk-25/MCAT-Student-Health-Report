WITH mcat_enr AS (
    SELECT
        ca.profile_id AS kaplan_user_id
        , ph.id AS kbs_enrollment_id
        , ph.created_on AS enroll_start_date
        , ph.expiration_date AS enroll_exp_date
        , prod.product_name || ' [' || product_code || ']' AS product
        , cl.code AS class_code
        , cl.start_date AS class_start_date
        , ROW_NUMBER() OVER (PARTITION BY ca.profile_id ORDER BY
            CASE WHEN prod.product_type = 'TUTORING' 
                 THEN 1 ELSE 0 END DESC
            , enroll_start_date DESC) AS enroll_rn
    FROM
        kbs_billing.purchase_history PH
    JOIN
        kaptest_common.course_access CA ON CA.enrollment_id = PH.id
    JOIN
        bi_reporting.vw_product_detail prod ON ph.product_id = prod.product_id
    LEFT JOIN
        kbs_ess.class cl ON ph.class_id = cl.id
    WHERE
        prod.program = 'MCAT'
        AND ph.status NOT IN ('Drop', 'Freeze')
        AND ph.id NOT IN (
            SELECT purchase_id FROM kbs_so.transaction WHERE code = '476'
        )
        AND cl.code in  ({class_code_placeholder})
)


select 
   mcat_enr.class_code
    , qs.kaplan_user_id
    , mcat_enr.kbs_enrollment_id
    , mcat_enr.enroll_start_date
    , mcat_enr.class_start_date
    , qs.quiz_session_id AS exam_result_id
    , qs.product_name as sequence_title
    , min(qs.quiz_session_created_at) AS date_created
    , COUNT(*) AS total_scored_items
    , COUNT(
        CASE WHEN qs.user_answer IS NOT NULL THEN 1 END
    ) AS total_scored_items_answered
    , SUM(CASE 
            WHEN qs.user_answer = qs.correct_answer THEN 1
            ELSE 0
        END) AS total_items_answered_correct
    , SUM(qs.answer_time*1000) AS total_scored_items_time_elapsed
    from kna.raw_aamc.quiz_session qs 
    JOIN mcat_enr
    ON qs.kaplan_user_id = mcat_enr.kaplan_user_id

    group by
    mcat_enr.class_code
    , qs.kaplan_user_id
    , mcat_enr.kbs_enrollment_id
    , qs.product_name
    , mcat_enr.enroll_start_date
    , mcat_enr.class_start_date
    , qs.quiz_session_id