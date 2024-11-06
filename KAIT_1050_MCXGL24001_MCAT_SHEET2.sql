WITH
mcat_enr AS (SELECT ca.profile_id
    , ph.id AS kbs_enrollment_id
    , ph.start_date AS enroll_start_date
    , ph.expiration_date AS enroll_exp_date
    , prod.product_name || ' [' || product_code || ']' AS product
    , cl.code AS class_code
    , cl.start_date AS class_start_date
    , row_number() OVER (
        PARTITION BY
            ca.profile_id
        ORDER BY
            CASE WHEN prod.product_type = 'TUTORING' THEN 1 ELSE 0 END DESC
            , enroll_start_date DESC
    ) AS enroll_rn
    FROM kbs_billing.purchase_history ph
    INNER JOIN kaptest_common.course_access ca
        ON ca.enrollment_id = ph.id
    INNER JOIN bi_reporting.vw_product_detail prod
        ON ph.product_id = prod.product_id
    LEFT JOIN kbs_ess.class cl
        ON ph.class_id = cl.id
    WHERE prod.program = 'MCAT'
        AND ph.status NOT IN ('Drop', 'Freeze')
        AND ph.id NOT IN (
            SELECT purchase_id FROM kbs_so.transaction WHERE code = '476'
        )
        AND cl.code = 'MCXGL24001' -- will need to pull for multiple class codes and put in different dashboards
)

SELECT
    mcat_enr.product
    , mcat_enr.class_code
    , actf.business_enrollment_id AS kbs_enrollment_id
    , mcat_enr.enroll_start_date
    , datediff(
        DAY, mcat_enr.enroll_start_date, actf.date_created
    ) AS days_from_start
    , actf.date_created
    , actf.date_completed
    , mcat_enr.class_start_date
    , actf.activity_name AS sequence_name
    , actf.activity_title AS sequence_title
    , actf.activity_type
    , actf.activity_subtype
    , actf.total_items
    , actf.total_scored_items
    , actf.total_scored_items_answered
    , actf.total_scored_items_answered_correct
    , ca.profile_id AS kaplan_user_id
    , actf.activity_id AS sequence_id
FROM kna.student_performance.activity_fact actf
INNER JOIN kaptest_common.course_access ca
    ON ca.enrollment_id = actf.business_enrollment_id
INNER JOIN mcat_enr
    ON ca.enrollment_id = mcat_enr.kbs_enrollment_id
WHERE actf.business_system_id = 'KBS'
