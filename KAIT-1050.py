import json
import shutil
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import pygsheets
import yaml
from common_utils import compose_email, connect_to_db, tableauLogger

report_name = 'MCAT Student Health - MCXGL24001'
gc = pygsheets.authorize(service_file='ktp-datasci-py-9ceeec0a3552.json')


def read_from_gsheets(sheet_id, tab_name):

    _sheet = gc.open_by_key(sheet_id)
    _wksheet = _sheet.worksheet('title', tab_name)
    _df = _wksheet.get_as_df()

    return _df


def get_seq_map():

    # _seq_map_df = pd.read_csv('sequence_map.csv')
    _seq_map_df = read_from_gsheets(
        '1Dk4eufwfTK6JSyP3SfZU5CtXMppsvd9MumiLnEfToeE', 'sequence data'
    )

    return _seq_map_df


def load_query(file_path):
    with open(file_path, 'r') as fp:
        raw_q = ''.join(fp.readlines())

    wilder_query = raw_q.replace('%%', '^^').replace('%', '%%').replace('^^', '%%')

    return wilder_query


def calculate_week_number(date):
    start_of_year = pd.Timestamp(year=date.year, month=1, day=1)
    weekday_before_start = start_of_year.weekday() + 1

    week_number = int(((date - start_of_year).days + weekday_before_start) / 7) + 1
    return week_number


def load_to_gsheets(df_in, sheet_id, tab_name):

    sheet = gc.open_by_key(sheet_id)
    worksheet = sheet.worksheet('title', tab_name)
    worksheet.clear()
    worksheet.set_dataframe(df_in, (1, 1), fit=True, nan='')


def get_sheet_1_data():

    conn = connect_to_db('redshift_prod')

    query_mcat_all_fl = load_query('KAIT-1050_mcat_all.sql')
    student_details_query = load_query('KAIT-1050_student_detail.sql')
    aamc_score_query = load_query('KAIT-1050_aamc_scores.sql')

    mcat_all_fl = pd.read_sql(query_mcat_all_fl, conn)

    # Filling all null values to zero to calculate total scaled scores
    mcat_all_fl['scaled_score'] = (
        pd.to_numeric(mcat_all_fl['cars_score'], errors='coerce').fillna(0)
        + pd.to_numeric(mcat_all_fl['psychsoc_score'], errors='coerce').fillna(0)
        + pd.to_numeric(mcat_all_fl['chemphys_score'], errors='coerce').fillna(0)
        + pd.to_numeric(mcat_all_fl['biobiochem_score'], errors='coerce').fillna(0)
        + pd.to_numeric(mcat_all_fl['verbal_score'], errors='coerce').fillna(0)
        + pd.to_numeric(mcat_all_fl['math_score'], errors='coerce').fillna(0)
        + pd.to_numeric(mcat_all_fl['overall_score'], errors='coerce').fillna(0)
    )

    student_details_df = pd.read_sql(student_details_query, conn)

    student_details_df['kbs_enrollment_id'] = student_details_df['kbs_enrollment_id'].astype(str)

    # creating student information table
    student_details_df = student_details_df.rename(
        columns={
            'person_first_name': 'First Name',
            'person_last_name': 'Last Name',
            'kbs_enrollment_id': 'Enrollment ID',
            'person_student_id': 'Student ID',
            'person_email': 'Email',
        }
    )
    student_details_df = student_details_df.drop(columns=['person_entry_date'])

    aamc_score_scaled = pd.read_sql(aamc_score_query, conn)

    aamc_score_scaled['kbs_enrollment_id'] = aamc_score_scaled['kbs_enrollment_id'].astype(str)

    aamc_score_scaled_baseline = aamc_score_scaled.loc[
        aamc_score_scaled.groupby(['kbs_enrollment_id', 'product_name'])['date_created'].idxmin()
    ]

    aamc_score_scaled_ = aamc_score_scaled.loc[
        aamc_score_scaled.groupby(['kbs_enrollment_id', 'product_name'])['date_created'].idxmax()
    ]

    mcat_all_fl['date_created'] = pd.to_datetime(mcat_all_fl['date_created'])

    mcat_all_fl = mcat_all_fl.loc[
        mcat_all_fl.groupby(['kbs_enrollment_id', 'sequence_name'])['date_created'].idxmax()
    ]

    mcat_fl_1 = mcat_all_fl[mcat_all_fl['sequence_name'] == 'mcat22-fl-1-full']
    mcat_fl_1 = mcat_fl_1[['kbs_enrollment_id', 'scaled_score', 'date_created']]
    mcat_fl_1 = mcat_fl_1.rename(
        columns={
            'kbs_enrollment_id': 'Enrollment ID',
            'scaled_score': 'Kaplan FL 1',
            'date_created': 'date_created_Kaplan_FL_1',
        }
    )

    mcat_fl_2 = mcat_all_fl[mcat_all_fl['sequence_name'] == 'mcat22-fl-2-full']
    mcat_fl_2 = mcat_fl_2[['kbs_enrollment_id', 'scaled_score', 'date_created']]
    mcat_fl_2 = mcat_fl_2.rename(
        columns={
            'kbs_enrollment_id': 'Enrollment ID',
            'scaled_score': 'Kaplan FL 2',
            'date_created': 'date_created_Kaplan_FL_2',
        }
    )

    mcat_fl_3 = mcat_all_fl[mcat_all_fl['sequence_name'] == 'mcat22-fl-3-full']
    mcat_fl_3 = mcat_fl_3[['kbs_enrollment_id', 'scaled_score', 'date_created']]
    mcat_fl_3 = mcat_fl_3.rename(
        columns={
            'kbs_enrollment_id': 'Enrollment ID',
            'scaled_score': 'Kaplan FL 3',
            'date_created': 'date_created_Kaplan_FL_3',
        }
    )

    mcat_fl_4 = mcat_all_fl[mcat_all_fl['sequence_name'] == 'mcat22-fl-4-full']
    mcat_fl_4 = mcat_fl_4[['kbs_enrollment_id', 'scaled_score', 'date_created']]

    mcat_fl_4 = mcat_fl_4.rename(
        columns={
            'kbs_enrollment_id': 'Enrollment ID',
            'scaled_score': 'Kaplan FL 4',
            'date_created': 'date_created_Kaplan_FL_4',
        }
    )

    mcat_fl_5 = mcat_all_fl[mcat_all_fl['sequence_name'] == 'mcat-fl-2-1b6e5']
    mcat_fl_5 = mcat_fl_5[['kbs_enrollment_id', 'scaled_score', 'date_created']]

    mcat_fl_5 = mcat_fl_5.rename(
        columns={
            'kbs_enrollment_id': 'Enrollment ID',
            'scaled_score': 'Kaplan FL 5',
            'date_created': 'date_created_Kaplan_FL_5',
        }
    )

    # Merging all scores dataframe into one
    automation_df = pd.merge(student_details_df, mcat_fl_1, on='Enrollment ID', how='left')
    automation_df = pd.merge(automation_df, mcat_fl_2, on='Enrollment ID', how='left')
    automation_df = pd.merge(automation_df, mcat_fl_3, on='Enrollment ID', how='left')
    automation_df = pd.merge(automation_df, mcat_fl_4, on='Enrollment ID', how='left')
    automation_df = pd.merge(automation_df, mcat_fl_5, on='Enrollment ID', how='left')

    automation_df = automation_df.drop_duplicates(subset='Student ID', keep='last')

    aamc_score_scaled_['kbs_enrollment_id'] = aamc_score_scaled_['kbs_enrollment_id'].astype(str)

    # creating table for scaled score of AAMC 1 to 5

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
        columns={'scaled_score': 'AAMC Free Practice Exam', 'date_created': 'date_created_AAMC5',}
    )

    # Merging all AAMC scaled scores into one datafrmae
    automation_df = pd.merge(
        automation_df, aamc1, left_on='Enrollment ID', right_on='kbs_enrollment_id', how='left'
    )
    automation_df = automation_df.drop(columns=['kbs_enrollment_id'])

    automation_df = pd.merge(
        automation_df, aamc2, left_on='Enrollment ID', right_on='kbs_enrollment_id', how='left'
    )
    automation_df = automation_df.drop(columns=['kbs_enrollment_id'])

    automation_df = pd.merge(
        automation_df, aamc3, left_on='Enrollment ID', right_on='kbs_enrollment_id', how='left'
    )
    automation_df = automation_df.drop(columns=['kbs_enrollment_id'])

    automation_df = pd.merge(
        automation_df, aamc4, left_on='Enrollment ID', right_on='kbs_enrollment_id', how='left'
    )
    automation_df = automation_df.drop(columns=['kbs_enrollment_id'])

    automation_df = pd.merge(
        automation_df, aamc5, left_on='Enrollment ID', right_on='kbs_enrollment_id', how='left'
    )
    automation_df = automation_df.drop(columns=['kbs_enrollment_id'])

    # Adding a column Baseline Score
    automation_df.insert(
        automation_df.columns.get_loc('enroll_start_date') + 1,
        'Baseline Score',
        automation_df['AAMC FL1'],
    )

    # Adding a column 515+/15+ Goal Score
    automation_df.insert(
        automation_df.columns.get_loc('Baseline Score') + 1, '515+/15+ Goal Score', 0
    )

    # Adding values in column 515+/15+ Goal Score
    automation_df['515+/15+ Goal Score'] = np.where(
        automation_df['Baseline Score'] >= 500, 515, automation_df['Baseline Score'] + 15
    )

    aamc_score_scaled_1 = aamc_score_scaled_baseline[
        aamc_score_scaled_baseline['product_name'] == 'MCAT Official Prep Practice Exam 1'
    ]

    aamc_score_scaled['kbs_enrollment_id'] = aamc_score_scaled['kbs_enrollment_id'].astype(
        str
    )  # changing data type

    # Merging automation_df to aamc_score_scaled_1 to get exam_completed column
    automation_df = automation_df.merge(
        aamc_score_scaled_1[['kbs_enrollment_id', 'exam_completed']],
        left_on='Enrollment ID',
        right_on='kbs_enrollment_id',
        how='left',
    )

    automation_df['Baseline Completed_helper'] = automation_df['exam_completed'].apply(
        lambda x: True if x == 1 else False
    )

    automation_df.insert(
        automation_df.columns.get_loc('enroll_start_date') + 1,
        'Baseline Completed',
        automation_df['Baseline Completed_helper'],
    )

    automation_df.drop(
        ['exam_completed', 'kbs_enrollment_id', 'Baseline Completed_helper'], axis=1, inplace=True,
    )

    automation_df.drop(['AAMC FL1'], axis=1, inplace=True)
    automation_df.insert(
        automation_df.columns.get_loc('Baseline Score') + 1,
        'date_created_Baseline Score',
        automation_df['date_created_AAMC1'],
    )
    automation_df = automation_df.drop(columns=['date_created_AAMC1'])
    # changing date columns to datetime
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
        automation_df[date_cols].apply(lambda x: x.dt.strftime('%Y-%m-%d %H:%M')).fillna('')
    )
    automation_df = automation_df.fillna('')
    return automation_df


def get_sheet_2_data():

    conn = connect_to_db('redshift_prod')
    sql_query_mcat_all = load_query('KAIT_1050_MCXGL24001_MCAT_SHEET2.sql')

    mcat_all_act = pd.read_sql(sql_query_mcat_all, conn)  # Query Execution

    # change all date col to datetime
    init_date_cols = [col for col in mcat_all_act.columns.to_list() if 'date' in col]

    # mcat_all_act[init_date_cols] = mcat_all_act[init_date_cols].apply(
    #     lambda x: pd.to_datetime(x, errors='coerce')
    # )

    # Creating Map df for Enroll Questions and Enroll Quentions Answered
    # Calculating Enroll Sequence
    # pjd 29 Oct:
    #   this method gives you both sets of rollups in one operation, one DataFrame to join to
    #   it also allows you to set the new column names here, avoiding 'column_x' etc post-merge

    enr_rollup_df = mcat_all_act.groupby(['kbs_enrollment_id']).agg(
        enr_total_scored=('total_scored_items', np.sum),
        enr_total_answ=('total_scored_items_answered', np.sum),
        enr_sequences=('sequence_id', 'nunique'),
    )

    # Creating dictionary for Refined Type
    # Creating dictionary for Duration
    # pjd 29 Oct:
    #   I put this in a function so I can swap out the csv logic for gsheets without touching anything here

    seq_map_df = get_seq_map()

    # pjd 29 Oct:
    #   if making a copy of the original DataFrame, you probably want to use .copy()
    #   that said, mcal_all_act isn't used again after this point, so do you need the copy?

    mcat_all_act_copy = mcat_all_act.copy()

    mcat_merged = mcat_all_act_copy.merge(enr_rollup_df, on='kbs_enrollment_id', how='inner')
    mcat_merged = mcat_merged.merge(seq_map_df, on='sequence_name', how='inner')

    # pjd 31 Oct:
    #   we only needed to coerce to datetime to use the week calculator function
    #   however, pandas has native week calculation, and we can do any needed coercion
    #   on the fly when generating the new columns

    #     mcat_merged['week_bucket'] = mcat_merged['class_start_date'].dt.isocalendar().week

    #     mcat_merged['sequence_week'] = (
    #         mcat_merged['date_completed'].astype('datetime64[ns]').dt.isocalendar().week.astype(float)
    #     )

    mcat_merged['week_bucket'] = (
        mcat_merged['class_start_date'].astype('datetime64[ns]').apply(calculate_week_number)
    )

    mcat_merged['sequence_week'] = (
        mcat_merged['date_completed']
        .astype('datetime64[ns]')
        .apply(lambda x: calculate_week_number(x) if pd.notna(x) else "")
    )

    # pjd 29 Oct:
    #   here's the final column map - only the DataFrame cols we need, and their translations
    #   the unwanted columns get dropped by the .values() operation appended to the rename
    #   (this method can also be used to re-order columns, as the resultant DataFrame will have
    #    the order specified by this map.)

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
    }

    merged_df_mcat_all = mcat_merged.rename(columns=col_map)[col_map.values()]

    date_cols = merged_df_mcat_all.select_dtypes('datetime64[ns]').columns.to_list()

    # merged_df_mcat_all[date_cols] = (
    #     merged_df_mcat_all[date_cols].apply(lambda x: x.dt.strftime('%Y-%m-%d %H:%M')).fillna('')
    # )

    merged_df_mcat_all = merged_df_mcat_all.fillna('')

    return merged_df_mcat_all


def main():
    ###
    # Mail Things
    now = datetime.now() - timedelta(hours=5)
    file_now = now.strftime('%Y%m%d_%H%M')
    mail_now = now.strftime('%d %b %Y %H:%M')

    recipients = ['anup.pillai@kaplan.com', 'mohit.kumar@kaplan.edu']

    default_msg_body = """KTP Business Intelligence
    business.intelligence@kaplan.com
    Need to request data, or update an existing report? Please fill out our form:
    http://kaplansurvey.com/admin/request/index.php?form=request_bireport
    Any attachments can be emailed to us, just reference the name of your request in your email."""

    mail_params = {
        'subject': report_name + ' was executed at ' + mail_now,
        'to': recipients,
    }

    mail_params['body'] = default_msg_body.replace('\n', '<br>')

    generated_files = []

    gsheet_id = '1Ow_UotK9Y5pS7uFtECu2EtL76Yh03TCPQxp6Zl3SL3w'

    s1_tab = 'Sheet1'
    # s2_tab = 'Sheet2'
    s2_tab = 'Sheet2_IMPORTRANGE'

    s1_csv_file = f'{report_name}_{s1_tab} - {file_now}.csv'
    s2_csv_file = f'{report_name}_{s2_tab} - {file_now}.csv'

    s1df = get_sheet_1_data()
    load_to_gsheets(s1df, gsheet_id, s1_tab)
    s1df.to_csv(s1_csv_file, index=False)
    generated_files.append(s1_csv_file)
    print(f'{s1_tab} - {s1df.shape[0]} records')

    s2df = get_sheet_2_data()
    load_to_gsheets(s2df, gsheet_id, s2_tab)
    s2df.to_csv(s2_csv_file, index=False)
    generated_files.append(s2_csv_file)
    print(f'{s2_tab} - {s2df.shape[0]} records')

    mail_params['attachments'] = generated_files
    compose_email(sender='business.intelligence@kaplan.com', **mail_params)

    for gfile in generated_files:
        shutil.move(gfile, 'archive/')


if __name__ == '__main__':

    log_obj = tableauLogger(job=report_name, repo='PYNS')

    main()

    log_obj.close_log()
###
