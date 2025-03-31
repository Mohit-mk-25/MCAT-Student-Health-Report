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

SELECT
    mcat_enr.class_code
    , flt.kaplan_user_id
    , mcat_enr.kbs_enrollment_id
    , mcat_enr.enroll_start_date
    , mcat_enr.class_start_date
    , flt.exam_result_id
    , flt.product_name
    , min(flt.exam_result_created_at) AS date_created
    , max(CASE WHEN flt.state = 'complete' THEN 1 ELSE 0 END) AS exam_completed
    , max(flt.total_scaled_score) AS scaled_score
    , max(
        CASE
            WHEN
                flt.exam_section_name = 'Critical Analysis and Reasoning Skills' 
            THEN flt.section_scaled_score
        END
    ) AS cars_score
    , max(
        CASE
            WHEN
                flt.exam_section_name = 'Biological and Biochemical Foundations of Living Systems' 
            THEN flt.section_scaled_score
        END
    ) AS biobiochem_score
    , max(
        CASE
            WHEN
                flt.exam_section_name = 'Chemical and Physical Foundations of Biological Systems' 
            THEN flt.section_scaled_score
        END
    ) AS chemphys_score
    , max(
        CASE
            WHEN
                flt.exam_section_name = 'Psychological, Social, and Biological Foundations of Behavior' 
            THEN flt.section_scaled_score
        END
    ) AS psychsoc_score
    -- we may not be able to trust this; depends on data coming in
    , COUNT(*) AS total_scored_items
    , SUM(flt.answer_time*1000) AS total_scored_items_time_elapsed
    , COUNT(
        CASE WHEN flt.user_answer IS NOT NULL THEN 1 END
    ) AS total_scored_items_answered
    , SUM(
        CASE
            WHEN
                flt.answer_time > 5 AND flt.user_answer IS NOT NULL THEN 1
            ELSE 0
        END
    ) AS total_scored_items_ans_over_5_sec
    , SUM(CASE 
            WHEN flt.user_answer = flt.correct_answer THEN 1
            ELSE 0
        END) AS total_items_answered_correct
        
FROM kna.raw_aamc.vw_exam_result flt
JOIN mcat_enr
    ON flt.kaplan_user_id = mcat_enr.kaplan_user_id
WHERE
    flt.product_name IN (
        'MCAT Official Prep Practice Exam 1'
        , 'MCAT Official Prep Practice Exam 2'
        , 'MCAT Official Prep Practice Exam 3'
        , 'MCAT Official Prep Practice Exam 4'
        , 'MCAT Official Prep Free Practice Exam (Scored)'
    )
GROUP BY
    mcat_enr.class_code
    , flt.kaplan_user_id
    , mcat_enr.kbs_enrollment_id
    , flt.exam_result_id
    , flt.product_name
    , mcat_enr.enroll_start_date
    , mcat_enr.class_start_date
