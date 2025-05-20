import json
import shutil
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import pygsheets
import yaml
from common_utils import compose_email, connect_to_db, tableauLogger

report_name = 'MCAT Student Health'

gc = pygsheets.authorize(service_file='ktp-datasci-py-9ceeec0a3552.json')


def read_from_gsheets(sheet_id, tab_name):

    _sheet = gc.open_by_key(sheet_id)
    _wksheet = _sheet.worksheet('title', tab_name)
    _df = _wksheet.get_as_df()

    return _df


def get_sequence_map():
    _seq_map_df = read_from_gsheets(
        '1Dk4eufwfTK6JSyP3SfZU5CtXMppsvd9MumiLnEfToeE', 'sequence data'
    )

    return _seq_map_df


def get_class_codes():
    _cl_gsheet_code = read_from_gsheets(
        '1Dk4eufwfTK6JSyP3SfZU5CtXMppsvd9MumiLnEfToeE', 'class mapping'
    )

    return _cl_gsheet_code


def load_query(file_path):
    with open(file_path, 'r') as fp:
        raw_q = ''.join(fp.readlines())

    wilder_query = raw_q.replace('%%', '^^').replace('%', '%%').replace('^^', '%%')

    cl_gsheet_code = get_class_codes()
    class_codes = (
        cl_gsheet_code.loc[cl_gsheet_code['Active'] == 1, 'Class code'].dropna().tolist()
    )
    formatted_class_codes = ', '.join(f"'{code}'" for code in class_codes)

    formatted_query = wilder_query.format(class_code_placeholder=formatted_class_codes)

    return formatted_query


def get_data_class_code(data, class_code):
    return data[data['class_code'].isin(class_code)]


def calculate_week_number(date):
    start_of_year = pd.Timestamp(year=date.year, month=1, day=1)
    weekday_before_start = start_of_year.weekday() + 1

    week_number = round(((date - start_of_year).days + weekday_before_start) / 7) + 1
    return week_number


def load_to_gsheets(df_in, sheet_id, tab_name):

    sheet = gc.open_by_key(sheet_id)
    worksheet = sheet.worksheet('title', tab_name)
    worksheet.clear()
    worksheet.set_dataframe(df_in, (1, 1), fit=True, nan='')


def get_sheet_1_data():
    conn = connect_to_db('redshift_prod')
    aamc_score_query = load_query('aamc_scores.sql')
    query_mcat_all_fl = load_query('mcat_all.sql')
    student_details_query = load_query('student_detail.sql')

    mcat_all_fl = pd.read_sql(query_mcat_all_fl, conn)

    mcat_all_fl = mcat_all_fl[mcat_all_fl['exam_completed'] == 1]
    mcat_all_fl = mcat_all_fl[mcat_all_fl['date_created'] >= mcat_all_fl['enroll_start_date']]
    mcat_all_fl['kbs_enrollment_id'] = mcat_all_fl['kbs_enrollment_id'].astype(str)

    mcat_all_fl['scaled_score'] = (
        pd.to_numeric(mcat_all_fl['cars_score'], errors='coerce').fillna(0)
        + pd.to_numeric(mcat_all_fl['psychsoc_score'], errors='coerce').fillna(0)
        + pd.to_numeric(mcat_all_fl['chemphys_score'], errors='coerce').fillna(0)
        + pd.to_numeric(mcat_all_fl['biobiochem_score'], errors='coerce').fillna(0)
        + pd.to_numeric(mcat_all_fl['verbal_score'], errors='coerce').fillna(0)
        + pd.to_numeric(mcat_all_fl['math_score'], errors='coerce').fillna(0)
    )

    student_details_df = pd.read_sql(student_details_query, conn)

    student_details_df['kbs_enrollment_id'] = student_details_df['kbs_enrollment_id'].astype(
        str
    )

    aamc_score_scaled = pd.read_sql(aamc_score_query, conn)

    aamc_score_scaled = aamc_score_scaled[aamc_score_scaled['exam_completed'] == 1]
    aamc_score_scaled = aamc_score_scaled[
        aamc_score_scaled['date_created'] >= aamc_score_scaled['enroll_start_date']
    ]
    aamc_score_scaled['kbs_enrollment_id'] = aamc_score_scaled['kbs_enrollment_id'].astype(
        str
    )

    aamc_score_scaled_baseline = aamc_score_scaled.loc[
        aamc_score_scaled.groupby(['kbs_enrollment_id', 'product_name'])[
            'date_created'
        ].idxmin()
    ]

    aamc_score_scaled_ = aamc_score_scaled.loc[
        aamc_score_scaled.groupby(['kbs_enrollment_id', 'product_name'])[
            'date_created'
        ].idxmax()
    ]

    mcat_all_fl['date_created'] = pd.to_datetime(mcat_all_fl['date_created'])

    mcat_all_fl = mcat_all_fl.loc[
        mcat_all_fl.groupby(['kbs_enrollment_id', 'sequence_name'])['date_created'].idxmax()
    ]

    mcat_fl_1 = mcat_all_fl[mcat_all_fl['sequence_name'] == 'mcat22-fl-1-full']
    mcat_fl_1 = mcat_fl_1[['kbs_enrollment_id', 'scaled_score', 'date_created']]

    mcat_fl_1 = mcat_fl_1.rename(
        columns={'scaled_score': 'Kaplan FL 1', 'date_created': 'date_created_Kaplan_FL_1'}
    )

    mcat_fl_2 = mcat_all_fl[mcat_all_fl['sequence_name'] == 'mcat22-fl-2-full']
    mcat_fl_2 = mcat_fl_2[['kbs_enrollment_id', 'scaled_score', 'date_created']]

    mcat_fl_2 = mcat_fl_2.rename(
        columns={'scaled_score': 'Kaplan FL 2', 'date_created': 'date_created_Kaplan_FL_2'}
    )

    mcat_fl_3 = mcat_all_fl[mcat_all_fl['sequence_name'] == 'mcat22-fl-3-full']
    mcat_fl_3 = mcat_fl_3[['kbs_enrollment_id', 'scaled_score', 'date_created']]

    mcat_fl_3 = mcat_fl_3.rename(
        columns={'scaled_score': 'Kaplan FL 3', 'date_created': 'date_created_Kaplan_FL_3'}
    )

    mcat_fl_4 = mcat_all_fl[mcat_all_fl['sequence_name'] == 'mcat22-fl-4-full']
    mcat_fl_4 = mcat_fl_4[['kbs_enrollment_id', 'scaled_score', 'date_created']]

    mcat_fl_4 = mcat_fl_4.rename(
        columns={'scaled_score': 'Kaplan FL 4', 'date_created': 'date_created_Kaplan_FL_4'}
    )

    mcat_fl_5 = mcat_all_fl[mcat_all_fl['sequence_name'] == 'mcat-fl-2-1b6e5']
    mcat_fl_5 = mcat_fl_5[['kbs_enrollment_id', 'scaled_score', 'date_created']]

    mcat_fl_5 = mcat_fl_5.rename(
        columns={'scaled_score': 'Kaplan FL 5', 'date_created': 'date_created_Kaplan_FL_5'}
    )

    automation_df = pd.merge(
        student_details_df, mcat_fl_1, on='kbs_enrollment_id', how='left'
    )
    automation_df = pd.merge(automation_df, mcat_fl_2, on='kbs_enrollment_id', how='left')
    automation_df = pd.merge(automation_df, mcat_fl_3, on='kbs_enrollment_id', how='left')
    automation_df = pd.merge(automation_df, mcat_fl_4, on='kbs_enrollment_id', how='left')
    automation_df = pd.merge(automation_df, mcat_fl_5, on='kbs_enrollment_id', how='left')

    automation_df = automation_df.drop_duplicates(subset='person_student_id', keep='last')

    aamc1 = aamc_score_scaled_baseline[
        aamc_score_scaled_baseline['product_name'] == 'MCAT Official Prep Practice Exam 1'
    ]

    aamc1 = aamc1[['kbs_enrollment_id', 'scaled_score', 'date_created']]

    aamc1 = aamc1.rename(
        columns={'scaled_score': 'AAMC FL1', 'date_created': 'date_created_AAMC1'}
    )

    aamc2 = aamc_score_scaled_[
        aamc_score_scaled_['product_name'] == 'MCAT Official Prep Practice Exam 2'
    ]

    aamc2 = aamc2[['kbs_enrollment_id', 'scaled_score', 'date_created']]

    aamc2 = aamc2.rename(
        columns={'scaled_score': 'AAMC FL2', 'date_created': 'date_created_AAMC2'}
    )

    aamc3 = aamc_score_scaled_[
        aamc_score_scaled_['product_name'] == 'MCAT Official Prep Practice Exam 3'
    ]

    aamc3 = aamc3[['kbs_enrollment_id', 'scaled_score', 'date_created']]

    aamc3 = aamc3.rename(
        columns={'scaled_score': 'AAMC FL3', 'date_created': 'date_created_AAMC3'}
    )

    aamc4 = aamc_score_scaled_[
        aamc_score_scaled_['product_name'] == 'MCAT Official Prep Practice Exam 4'
    ]

    aamc4 = aamc4[['kbs_enrollment_id', 'scaled_score', 'date_created']]

    aamc4 = aamc4.rename(
        columns={'scaled_score': 'AAMC FL4', 'date_created': 'date_created_AAMC4'}
    )

    aamc5 = aamc_score_scaled_[
        aamc_score_scaled_['product_name'] == 'MCAT Official Prep Free Practice Exam (Scored)'
    ]

    aamc5 = aamc5[['kbs_enrollment_id', 'scaled_score', 'date_created']]

    aamc5 = aamc5.rename(
        columns={
            'scaled_score': 'AAMC Free Practice Exam',
            'date_created': 'date_created_AAMC5',
        }
    )

    automation_df = pd.merge(automation_df, aamc1, on='kbs_enrollment_id', how='left')
    automation_df = pd.merge(automation_df, aamc2, on='kbs_enrollment_id', how='left')
    automation_df = pd.merge(automation_df, aamc3, on='kbs_enrollment_id', how='left')
    automation_df = pd.merge(automation_df, aamc4, on='kbs_enrollment_id', how='left')
    automation_df = pd.merge(automation_df, aamc5, on='kbs_enrollment_id', how='left')

    automation_df['Baseline Score'] = automation_df['AAMC FL1']

    automation_df['515+/15+ Goal Score'] = np.where(
        automation_df['Baseline Score'].isna() | (automation_df['Baseline Score'] == 0),
        np.nan,
        np.where(
            automation_df['Baseline Score'] >= 500, 515, automation_df['Baseline Score'] + 15,
        ),
    )

    aamc_score_scaled_1 = aamc_score_scaled_baseline[
        aamc_score_scaled_baseline['product_name'] == 'MCAT Official Prep Practice Exam 1'
    ]

    aamc_score_scaled['kbs_enrollment_id'] = aamc_score_scaled['kbs_enrollment_id'].astype(
        str
    )

    automation_df = automation_df.merge(
        aamc_score_scaled_1[['kbs_enrollment_id', 'exam_completed']],
        on='kbs_enrollment_id',
        how='left',
    )

    automation_df['Baseline Completed'] = automation_df['exam_completed'].apply(
        lambda x: True if x == 1 else False
    )

    automation_df['date_created_Baseline Score'] = automation_df['date_created_AAMC1']

    automation_df.drop(
        ['exam_completed', 'AAMC FL1', 'date_created_AAMC1'], axis=1, inplace=True,
    )

    automation_df['Palladium Phone'] = ""
    automation_df['Phone (self-reported from survey)'] = ""
    automation_df['Test Date'] = ""
    automation_df['Mentor/SMS opt in'] = ""
    automation_df['Added to Simple Texting'] = ""
    automation_df['Assigned in Educator'] = ""
    automation_df['Welcome Email Sent'] = ""
    automation_df['Mentor Name'] = ""
    automation_df['Eligible for Guarantee?'] = ""
    automation_df['NOTES'] = ""
    automation_df['Kaplan Enrollment'] = ""

    date_cols_fl = [
        'date_created_Kaplan_FL_1',
        'date_created_Kaplan_FL_2',
        'date_created_Kaplan_FL_3',
        'date_created_Kaplan_FL_4',
        'date_created_Kaplan_FL_5',
    ]

    automation_df[date_cols_fl] = (
        automation_df[date_cols_fl].apply(lambda x: pd.to_datetime(x)).fillna('')
    )

    date_cols = automation_df.select_dtypes('datetime64[ns]').columns.to_list()

    automation_df[date_cols] = (
        automation_df[date_cols]
        .apply(
            lambda x: x.dt.strftime('%m-%d-%Y %H:%M') if x.name != 'enroll_start_date' else x
        )
        .fillna('')
    )

    col_map = {
        'person_first_name': 'First Name',
        'person_last_name': 'Last Name',
        'kbs_enrollment_id': 'Enrollment ID',
        'person_student_id': 'Student ID',
        'person_email': 'Email',
        'enroll_start_date': 'Enroll Date',
        'Palladium Phone': 'Palladium Phone',
        'Phone (self-reported from survey)': 'Phone (self-reported from survey)',
        'Test Date': 'Test Date',
        'Mentor/SMS opt in': 'Mentor/SMS opt in',
        'Added to Simple Texting': 'Added to Simple Texting',
        'Assigned in Educator': 'Assigned in Educator',
        'Welcome Email Sent': 'Welcome Email Sent',
        'Mentor Name': 'Mentor Name',
        'Baseline Completed': 'Baseline Completed',
        'Baseline Score': 'Baseline Score',
        '515+/15+ Goal Score': '515+/15+ Goal Score',
        'Kaplan FL 1': 'Kaplan FL 1',
        'Kaplan FL 2': 'Kaplan FL 2',
        'Kaplan FL 3': 'Kaplan FL 3',
        'Kaplan FL 4': 'Kaplan FL 4',
        'Kaplan FL 5': 'Kaplan FL 5',
        'AAMC FL2': 'AAMC FL2',
        'AAMC FL3': 'AAMC FL3',
        'AAMC FL4': 'AAMC FL4',
        'AAMC Free Practice Exam': 'AAMC Free Practice Exam',
        'Eligible for Guarantee?': 'Eligible for Guarantee?',
        'NOTES': 'NOTES',
        'date_created_Kaplan_FL_1': 'Date created Kaplan FL_1',
        'date_created_Kaplan_FL_2': 'Date created Kaplan FL_2',
        'date_created_Kaplan_FL_3': 'Date created Kaplan FL_3',
        'date_created_Kaplan_FL_4': 'Date created Kaplan FL_4',
        'date_created_Kaplan_FL_5': 'Date created Kaplan FL_5',
        'date_created_Baseline Score': 'Date created Baseline Score',
        'date_created_AAMC2': 'Date created AAMC2',
        'date_created_AAMC3': 'Date created AAMC3',
        'date_created_AAMC4': 'Date created AAMC4',
        'date_created_AAMC5': 'Date created AAMC5',
        'class_code': 'class_code',
    }

    automation_df = automation_df.rename(columns=col_map)[col_map.values()]
    automation_df['Enrollment ID'] = automation_df['Enrollment ID'].astype(int)
    automation_df['Student ID'] = automation_df['Student ID'].astype(int)
    automation_df = automation_df.fillna('')

    return automation_df


def get_sheet_2_data():
    conn = connect_to_db('redshift_prod')
    sql_query_mcat_all = load_query('mcat_activity.sql')
    sql_query_aamc_score = load_query('aamc_scores.sql')
    sql_quiz_score = load_query('mcat_quiz.sql')
    quiz_score = pd.read_sql(sql_quiz_score, conn)
    mcat_act_raw = pd.read_sql(sql_query_mcat_all, conn)
    aamc_score_all = pd.read_sql(sql_query_aamc_score, conn)

    mcat_act_raw = mcat_act_raw[mcat_act_raw['status'] == 'completed']
    aamc_score_all = aamc_score_all[aamc_score_all["exam_completed"] == 1]

    mcat_act_raw = mcat_act_raw[
        mcat_act_raw['date_created'] >= mcat_act_raw['enroll_start_date']
    ]
    init_date_cols = [col for col in mcat_act_raw.columns.to_list() if 'date' in col]

    ## Adding more data for AAMC and quiz scores related items - start
    quiz_score = quiz_score[quiz_score['date_created'] >= quiz_score['enroll_start_date']]
    aamc_score_all = aamc_score_all[
        aamc_score_all['date_created'] >= aamc_score_all['enroll_start_date']
    ]

    req_mcat_act = mcat_act_raw[
        ~(
            (mcat_act_raw['activity_subtype'] == 'aamc')
            & (mcat_act_raw['activity_type'] == 'test')
        )
    ]

    score_append_baseline = aamc_score_all[
        aamc_score_all['product_name'] == 'MCAT Official Prep Practice Exam 1'
    ]
    score_append_baseline = score_append_baseline.loc[
        score_append_baseline.groupby(['kbs_enrollment_id', 'product_name'])[
            'date_created'
        ].idxmin()
    ]

    score_append_Rest = aamc_score_all[
        aamc_score_all['product_name'] != 'MCAT Official Prep Practice Exam 1'
    ]
    score_append_Rest = score_append_Rest.loc[
        score_append_Rest.groupby(['kbs_enrollment_id', 'product_name'])[
            'date_created'
        ].idxmax()
    ]

    score_append_all = pd.concat(
        [score_append_baseline, score_append_Rest], axis=0, ignore_index=True
    )

    score_append_all['date_completed'] = score_append_all['date_created']
    score_append_all['sequence_name'] = score_append_all["product_name"]
    score_append_all['activity_type'] = 'aamc'
    score_append_all['activity_subtype'] = 'aamc-fl'
    score_append_all['total_items'] = score_append_all['total_scored_items']

    col_map_to_act = {
        'class_code': 'class_code',
        'kbs_enrollment_id': 'kbs_enrollment_id',
        'enroll_start_date': 'enroll_start_date',
        'date_created': 'date_created',
        'date_completed': 'date_completed',
        'exam_completed': 'status',
        'class_start_date': 'class_start_date',
        'sequence_name': 'sequence_name',
        'product_name': 'sequence_title',
        'activity_type': 'activity_type',
        'activity_subtype': 'activity_subtype',
        'total_items': 'total_items',
        'total_scored_items': 'total_scored_items',
        'total_scored_items_answered': 'total_scored_items_answered',
        'total_items_answered_correct': 'total_scored_items_answered_correct',
        'kaplan_user_id': 'kaplan_user_id',
        'exam_result_id': 'sequence_id',
        'total_scored_items_time_elapsed': 'total_scored_items_time_elapsed',
    }
    score_append_all = score_append_all.rename(columns=col_map_to_act)[
        col_map_to_act.values()
    ]

    quiz_score['date_completed'] = quiz_score['date_created']
    quiz_score['sequence_name'] = quiz_score['sequence_title']
    quiz_score['activity_type'] = 'aamc-test'
    quiz_score['activity_subtype'] = 'aamc-test'
    quiz_score['exam_completed'] = 'completed'
    quiz_score['total_items'] = quiz_score['total_scored_items']

    quiz_score = quiz_score.rename(columns=col_map_to_act)[col_map_to_act.values()]

    mcat_all_act = pd.concat(
        [req_mcat_act, score_append_all, quiz_score], axis=0, ignore_index=True
    )
    mcat_all_act['kbs_enrollment_id'] = mcat_all_act['kbs_enrollment_id'].astype(int)
    ## Adding more data for AAMC and quiz scores related items - End

    enr_rollup_df = mcat_all_act.groupby(['kbs_enrollment_id']).agg(
        enr_total_scored=('total_scored_items', np.sum),
        enr_total_answ=('total_scored_items_answered', np.sum),
        enr_sequences=('sequence_id', 'nunique'),
    )

    seq_map_df = get_sequence_map()

    mcat_merged = mcat_all_act.merge(enr_rollup_df, on='kbs_enrollment_id', how='inner')
    mcat_merged = mcat_merged.merge(seq_map_df, on='sequence_name', how='left')

    mcat_merged['week_bucket'] = (
        mcat_merged['class_start_date'].astype('datetime64[ns]').apply(calculate_week_number)
    )

    mcat_merged['sequence_week'] = (
        mcat_merged['date_completed']
        .astype('datetime64[ns]')
        .apply(lambda x: calculate_week_number(x) if pd.notna(x) else "")
    )

    col_map = {
        'kbs_enrollment_id': 'KBS Enrollment ID',
        'enroll_start_date': 'Enroll Start Date',
        'date_completed': 'Sequence Date Completed',
        'class_start_date': 'Class Start Date',
        'sequence_name': 'Sequence Name',
        'sequence_title': 'Sequence Title',
        'activity_type': 'Sequence Type',
        'total_items': 'Total Items',
        'total_scored_items': 'Total Scored Items',
        'total_scored_items_answered': 'Total Scored Items Answered',
        'total_scored_items_answered_correct': 'Total Scored Items Answered Correct',
        'refined_type': 'Refined Type',
        'duration': 'Duration',
        'week_bucket': 'Week Bucket',
        'sequence_week': 'Sequence Week',
        'enr_total_scored': 'Enroll Questions',
        'enr_total_answ': 'Enroll Questions Answered',
        'enr_sequences': 'Enroll Sequences',
        'total_scored_items_time_elapsed': 'total_scored_items_time_elapsed',
        'class_code': 'class_code',
    }

    merged_df_mcat_all = mcat_merged.rename(columns=col_map)[col_map.values()]
    merged_df_mcat_all['KBS Enrollment ID'] = merged_df_mcat_all['KBS Enrollment ID'].astype(
        int
    )

    merged_df_mcat_all = merged_df_mcat_all.fillna('')

    return merged_df_mcat_all


def main():

    # Mail Things
    now = datetime.now() - timedelta(hours=5)
    file_now = now.strftime('%Y%m%d_%H%M')
    mail_now = now.strftime('%d %b %Y %H:%M')

    recipients = ['anup.pillai@kaplan.com', 'mohit.kumar@kaplan.edu']

    default_msg_body = """KTP Business Intelligence
    business.intelligence@kaplan.com
    Need to request data, or update an existing report? Please fill out our form:
    http://kaplansurvey.com/admin/request/index.php?form=request_bireport

    """

    mail_params = {
        'subject': report_name + ' was executed at ' + mail_now,
        'to': recipients,
    }

    mail_params['body'] = default_msg_body.replace('\n', '<br>')

    generated_files = []

    # Automation Process
    cl_gsheet_code = get_class_codes()
    cl_gsheet_code = cl_gsheet_code[cl_gsheet_code['Active'] == 1]
    class_code_sheet_df = (
        cl_gsheet_code.groupby('Sheet ID')['Class code']
        .apply(list)
        .reset_index(name='Class Codes')
    )

    class_codes = class_code_sheet_df['Class Codes'].dropna()
    gsheet_ids = class_code_sheet_df['Sheet ID'].dropna()

    data_scaled_score = get_sheet_1_data()
    data_mcat_act_all = get_sheet_2_data()

    for cl_code, sheet_ids in zip(class_codes, gsheet_ids):

        data_scaled_score_filtered = pd.DataFrame()
        data_mcat_act_all_filtered = pd.DataFrame()

        data_scaled_score_filtered = get_data_class_code(data_scaled_score, cl_code)

        # data_scaled_score_filtered = data_scaled_score_filtered.drop(columns=['class_code'])

        data_mcat_act_all_filtered = get_data_class_code(data_mcat_act_all, cl_code)
        # data_mcat_act_all_filtered = data_mcat_act_all_filtered.drop(columns=['class_code'])

        s1_tab = 'Sheet1_IMPORTRANGE'
        s2_tab = 'Sheet2_IMPORTED_Tableau'
        s1_csv_file = f'{report_name}_{cl_code}_{s1_tab}__{file_now}.csv'
        s2_csv_file = f'{report_name}_{cl_code}_{s2_tab}__{file_now}.csv'

        load_to_gsheets(data_scaled_score_filtered, sheet_ids, s1_tab)
        data_scaled_score_filtered.to_csv(s1_csv_file, index=False)
        generated_files.append(s1_csv_file)

        load_to_gsheets(data_mcat_act_all_filtered, sheet_ids, s2_tab)
        data_mcat_act_all_filtered.to_csv(s2_csv_file, index=False)
        generated_files.append(s2_csv_file)

    # mail_params['attachments'] = generated_files
    compose_email(sender='business.intelligence@kaplan.com', **mail_params)

    for gfile in set(generated_files):
        shutil.move(gfile, 'archive/')


if __name__ == '__main__':

    log_obj = tableauLogger(job=report_name, repo='PYNS')

    main()

    log_obj.close_log()
###
