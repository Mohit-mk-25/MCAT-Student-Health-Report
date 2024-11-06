WITH mcat_enr AS (
    SELECT
        ca.profile_id
        , ph.id AS kbs_enrollment_id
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
    mcat_enr.product
    , mcat_enr.class_code
    , af.business_enrollment_id AS kbs_enrollment_id
    , af.student_id
    , mcat_enr.enroll_start_date
    , DATEDIFF(DAY, mcat_enr.enroll_start_date, af.date_created) AS days_from_start
    , af.date_created
    , af.activity_name AS sequence_name
    , af.activity_title AS sequence_title
    , af.activity_type
    , af.activity_subtype
    , MAX(CASE WHEN sf.score_name = 'cars_scaled-score' THEN sf.score_value END) AS cars_score
    , MAX(CASE WHEN sf.score_name = 'psychsoc_scaled-score' THEN sf.score_value END) AS psychsoc_score
    , MAX(CASE WHEN sf.score_name = 'chemphys_scaled-score' THEN sf.score_value END) AS chemphys_score
    , MAX(CASE WHEN sf.score_name = 'biobiochem_scaled-score' THEN sf.score_value END) AS biobiochem_score
    , MAX(CASE WHEN sf.score_name = 'verbal_scaled-score' THEN sf.score_value END) AS verbal_score
    , MAX(CASE WHEN sf.score_name = 'math_scaled-score' THEN sf.score_value END) AS math_score
    , MAX(CASE WHEN sf.score_name = 'overall_scaled-score' THEN sf.score_value END) AS overall_score
FROM
    kna.student_performance.activity_fact AS af
INNER JOIN
    kna.student_performance.score_fact AS sf ON af.business_enrollment_id = sf.business_enrollment_id
        AND af.activity_id = sf.activity_id
INNER JOIN
    mcat_enr ON sf.business_enrollment_id = mcat_enr.kbs_enrollment_id
WHERE
    af.business_system_id = 'KBS'
    AND af.activity_name IN ('mcat22-fl-1-full', 'mcat22-fl-2-full', 'mcat22-fl-3-full', 'mcat22-fl-4-full', 'mcat-fl-2-1b6e5')
    AND (sf.score_title LIKE '%_scaled-score%' OR sf.score_title LIKE '%_scaled_score%')
GROUP BY
    mcat_enr.product
    , mcat_enr.class_code
    , af.business_enrollment_id
    , af.student_id
    , mcat_enr.enroll_start_date
    , af.date_created
    , af.activity_name
    , af.activity_title
    , af.activity_type
    , af.activity_subtype;
