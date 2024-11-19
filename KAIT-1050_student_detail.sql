WITH mcat_enr AS (
    SELECT
        ca.profile_id AS kaplan_user_id
        , ph.id AS kbs_enrollment_id
        , ph.person_id
        , ph.start_date AS enroll_start_date
        , ph.expiration_date AS enroll_exp_date
        , prod.product_name || ' [' || prod.product_code || ']' AS product
        , cl.code AS class_code
        , ROW_NUMBER() OVER (PARTITION BY ca.profile_id ORDER BY
            CASE WHEN prod.product_type = 'TUTORING' THEN 1 ELSE 0 END DESC
            , enroll_start_date DESC) AS enroll_rn
    FROM
        kbs_billing.purchase_history AS ph
    INNER JOIN
        kaptest_common.course_access AS ca ON ca.enrollment_id = ph.id
    INNER JOIN
        bi_reporting.vw_product_detail AS prod ON ph.product_id = prod.product_id
    LEFT JOIN
        kbs_ess.class AS cl ON ph.class_id = cl.id
    WHERE
        prod.program = 'MCAT'
        AND ph.status NOT IN ('Drop', 'Freeze')
        AND ph.id NOT IN (SELECT purchase_id FROM kbs_so.transaction WHERE code = '476')
        AND cl.code = 'MCXGL24001' -- will need to pull for multiple class codes and put in different dashboards
)

SELECT
    pd.person_first_name
    , pd.person_last_name
    , mcat_enr.kbs_enrollment_id
    , mcat_enr.class_code
    , pd.person_student_id
    , pd.person_email
    , pd.person_entry_date
    , mcat_enr.enroll_start_date
FROM bi_reporting.person_detail AS pd
INNER JOIN
    mcat_enr ON pd.person_id = mcat_enr.person_id
GROUP BY
    pd.person_student_id
    , mcat_enr.kbs_enrollment_id
    , mcat_enr.class_code
    , pd.person_first_name
    , pd.person_last_name
    , pd.person_email
    , pd.person_entry_date
    , mcat_enr.enroll_start_date;
