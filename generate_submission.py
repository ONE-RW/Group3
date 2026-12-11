"""Build the assignment's PDF and PowerPoint drafts from project state."""
from pathlib import Path
import json
import shutil

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle
from reportlab.pdfgen import canvas
from reportlab.pdfbase.pdfmetrics import stringWidth
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

ROOT = Path(__file__).resolve().parent
metrics = json.loads((ROOT / '04_ETL_Files/etl_metrics.json').read_text(encoding='utf-8'))
before, after = metrics.get('before', {}), metrics.get('after', {})
loaded, extracted = metrics.get('rows_loaded', {}), metrics.get('rows_extracted', {})

error_rows = []
for item in metrics.get('error_summary', []):
    error_rows.append(f"| {item['source']} | {item['rule']} | {item['severity']} | {item['rows']} |")
quality = f"""# Data quality report — current ETL metrics

The JSON metrics file reflects the latest ETL invocation. The database run log distinguishes FULL from INCREMENTAL runs. In the current workspace the latest invocation was incremental and loaded zero new rows; the existing fact tables remain populated.

## Latest invocation and warehouse totals

| Measure | Count |
|---|---:|
| Rows extracted on latest invocation | {sum(extracted.values()):,} |
| New fact rows loaded on latest invocation | {sum(loaded.values()):,} |
| Rejected rows reported on latest invocation | {metrics.get('rejected_rows', 0):,} |
| Current loan fact rows | {after.get('fact_book_loans', 0):,} |
| Current digital fact rows | {after.get('fact_digital_downloads', 0):,} |
| Current room booking fact rows | {after.get('fact_room_bookings', 0):,} |
| Duplicate transaction IDs in warehouse | {after.get('duplicate_transaction_ids', 0)} |
| Duplicate booking IDs in warehouse | {after.get('duplicate_booking_ids', 0)} |
| Orphan loan-to-student references | {after.get('orphan_fk_loans', 0)} |

## Raw-source observations

| Source | Rows | Duplicate IDs/rows | Distinct dirty labels | Non-ISO dates |
|---|---:|---:|---:|---:|
| Books | {before.get('book_transactions', {}).get('rows', 0):,} | {before.get('book_transactions', {}).get('exact_duplicate_ids', 0):,} IDs | {before.get('book_transactions', {}).get('distinct_department_spellings', 0)} departments | {before.get('book_transactions', {}).get('non_iso_checkout_dates', 0):,} |
| Digital | {before.get('digital_usage', {}).get('rows', 0):,} | {before.get('digital_usage', {}).get('exact_duplicate_rows', 0):,} rows | {before.get('digital_usage', {}).get('distinct_resource_type_spellings', 0)} resource types | {before.get('digital_usage', {}).get('non_iso_dates', 0):,} |
| Bookings | {before.get('room_bookings', {}).get('rows', 0):,} | {before.get('room_bookings', {}).get('exact_duplicate_ids', 0):,} IDs | {before.get('room_bookings', {}).get('distinct_room_spellings', 0)} room labels | {before.get('room_bookings', {}).get('non_iso_dates', 0):,} |

## Error summary from latest invocation

| Source | Rule | Severity | Rows |
|---|---|---|---:|
{chr(10).join(error_rows)}

Dates, labels, duplicates, numeric ranges, null returns/durations, and walk-in bookings are handled by the rules in `transformation_rules.md`. Rejected counts are per invocation: incremental runs re-read the same source files and can report the same rejected rows again. Inputs are synthetic. See `etl_metrics.json`, `error_log_sample.txt`, and `etl_run_log` for the detailed record.
"""
(ROOT / '04_ETL_Files' / 'data_quality_report.md').write_text(quality, encoding='utf-8')

PAGES = [
('Project summary', 'University Library Analytics is a local data warehouse demonstration built for the FA1 group scenario. It consolidates circulation, digital-use, and study-room records into a MariaDB warehouse and provides repeatable ETL, SQL analytics, and a Streamlit dashboard.', [
('Purpose', 'Reduce manual monthly reconciliation and make historical library-use measures available from one consistent analytical model. The project uses a bottom-up dimensional approach with three facts at different grains and shared dimensions.'),
('Current state', f"The XAMPP MariaDB instance contains `library_dw`. Current fact tables hold {sum(after.get(k,0) for k in ('fact_book_loans','fact_digital_downloads','fact_room_bookings')):,} records. The latest metrics file is from an incremental run that loaded {sum(loaded.values()):,} new rows. The dashboard runs at http://localhost:8501 while active."),
('Submission status', 'This document is a team-reviewed draft. Member names, approvals, genuine screenshots, and contribution evidence must be completed by the group. The source data is synthetic, not university production data.')]),
('Problem and requirements', 'The scenario describes three independent legacy services and asks the team to provide a consolidated history, clean data, dimensional analysis, interactive visualizations, access controls, data quality evidence, and recovery planning.', [
('Business questions', 'The warehouse supports monthly service trends, department ranking, booking peaks, popular resources and rooms, loan-duration analysis, student-level comparisons, digital-versus-physical comparisons, and selected advanced analyses.'),
('Coverage', 'Source consolidation, pandas ETL, raw staging, dimensional facts, indexes, 16 labeled analytics sections, OLAP examples, and a three-view interactive dashboard are implemented. Quality checks and ETL run/error records are implemented.'),
('Boundary', 'Book transactions currently come from a synthetic CSV export. The brief describes a legacy MySQL lending system. A live source connector would be needed before claiming direct integration with that system.')]),
('Architecture and decisions', 'The logical architecture has four layers: source extracts, raw staging, Python transformation, and a MariaDB dimensional warehouse consumed by SQL reports and Streamlit.', [
('Modeling approach', 'A bottom-up Kimball-style approach was selected for clear business facts and conformed dimensions. The implementation is a fact constellation (galaxy), because loans, download batches, and bookings have different grains.'),
('Technology', 'XAMPP MariaDB 10.11 hosts the local schema. Python 3.13, pandas, SQLAlchemy, PyMySQL, and openpyxl implement ETL. Streamlit serves local reporting.'),
('Trade-off', 'Separate fact tables avoid mixing incompatible measures. Shared date and department dimensions enable cross-service comparisons. Ingestion is batch-based rather than real-time.')]),
('Source data and lineage', 'Current inputs live in `09_Source_Data` and are synthetic and reproducible through `generate_source_data.py`.', [
('Circulation', 'book_transactions.csv provides checkout/return events, student and ISBN references, dates, and department. books_catalog.csv and student_master.csv enrich the stream. This is an export file, not a connector to the MySQL source described by the scenario.'),
('Digital', 'digital_usage.xlsx is read across workbook sheets. The source sheet is retained during extraction because each sheet has its own declared date format.'),
('Room bookings', 'room_bookings.csv provides room, reservation date, time slot, student, duration, and purpose. Missing student identifiers map to an unknown member and a walk-in flag.'),
('Lineage', 'Raw rows are written to `stg_*` tables. Fact rows retain source transaction or booking IDs. Error records include source keys, rules, severity, and details.')]),
('Warehouse model', 'The model is a fact constellation with three facts and shared dimensions. Consult the ERD and SQL DDL together for full key and column details.', [
('Fact grains', 'fact_book_loans: one accepted checkout transaction. fact_digital_downloads: one source row for resource, user type, faculty/department, and date. fact_room_bookings: one accepted reservation.'),
('Conformed dimensions', 'dim_date supports calendar hierarchy, weekday, ISO week, and academic term. dim_department and dim_department_alias standardize departmental names.'),
('Service dimensions', 'dim_student supports levels and departments; dim_resource unifies books and digital items; dim_user_type classifies audiences; dim_room and dim_time_slot describe operations.'),
('Measures', 'Additive measures include loan_count, download_count, booking_count, and duration_hours. Loan duration is averaged only for returned loans.')]),
('Data dictionary and integrity', 'The DDL in `03_Database_Files` is authoritative. The fact constellation separates measures by event grain.', [
('Facts', 'Loan facts store checkout/return dates, student, department, resource, and return state. Digital facts store date, audience, department, resource, download count, and optional duration. Booking facts store date, slot, room, student, department, purpose, duration, and walk-in state.'),
('Dimensions', 'Calendar; department and alias; student; resource; user type; room; and time slot. Student natural IDs are sensitive and should be restricted.'),
('Operations tables', '`stg_*` tables hold raw text. `etl_run_log` records run status/counts, and `etl_error_log` captures data-quality events.'),
('Constraints', 'Primary/foreign keys, natural-key uniqueness, enumerated categories, and access-path indexes are declared in the schema scripts.')]),
('ETL process', 'The pipeline in `04_ETL_Files/etl_script.py` extracts source files, stages rows, cleans and validates them with pandas, loads dimensions, then loads facts and operational logs.', [
('Run modes', '`--mode full` reloads facts and ETL error detail. `--mode incremental` adds new events using transaction/booking IDs and digital row fingerprints. Staging refreshes on either mode.'),
('Failure handling', 'Runs start as RUNNING and finish SUCCESS or FAILED. Failures leave staging for diagnosis. Inspect run status and error details before retrying.'),
('Refresh', 'There is no scheduler. Back up incoming files, validate them, run incremental ETL, and inspect the reconciliation. Full mode is for intentional rebuilds.'),
('Credentials', 'Connection settings use DB_HOST, DB_PORT, DB_USER, DB_PASS, and DB_NAME. The observed local load used XAMPP root; use restricted accounts for shared use.')]),
('Data quality results', 'ETL metrics and error files report extracted/loaded counts, duplicate checks, missing data, and rejected/fixed/flagged outcomes.', [
('Latest run and warehouse state', f"The current metrics file records {sum(extracted.values()):,} extracted source rows, {sum(loaded.values()):,} newly loaded rows, and {metrics.get('rejected_rows','n/a')} rejected rows. The warehouse currently contains {after.get('fact_book_loans',0):,} loans, {after.get('fact_digital_downloads',0):,} digital rows, and {after.get('fact_room_bookings',0):,} bookings. See etl_run_log to distinguish full and incremental runs."),
('Controls', 'Department, faculty, resource, room, and slot variants are standardized. Dates are parsed using source-specific formats. Duplicate and invalid records are rejected. Missing return dates and reading durations remain NULL rather than being fabricated.'),
('Interpretation', 'Rejected means excluded from facts. Fixed or flagged records follow a documented rule. Invalid source records can be reported again on each incremental run; counts are per run, not lifetime unique incidents.'),
('Caveat', 'Generated records cannot establish real institutional usage. Digital-versus-physical comparisons are descriptive, not causal.')]),
('Analytics and OLAP', 'The analytics package contains 16 labeled sections covering the required business questions and OLAP patterns.', [
('Reporting', 'Monthly service counts and month-over-month changes; department ranking; booking peaks by day and period; popular books and journals; returned-loan duration by department/category.'),
('OLAP', 'Year-to-quarter-to-month-to-day drill-down; daily to weekly/monthly roll-up; Q1 2024 slicing; department/resource/time dicing; and a resource-type pivot.'),
('Advanced examples', 'Department-month correlation is used because digital events have no student IDs. A linear trend and trailing-window anomalies are teaching examples, not validated production models.'),
('Limit', 'Department-month correlation is ecological and cannot establish individual behavior. Counts from different services have different meanings.')]),
('Dashboard and findings', 'The Streamlit app has Executive, Departments, and Operations views with a month selector. It omits direct student identifiers.', [
('Executive', 'Monthly KPIs and multi-year service trends for loans, download counts, and room bookings.'),
('Departments', 'Monthly activity comparison and a digital resource-type pivot by department.'),
('Operations', 'Booking counts by time slot, room, weekday, and stated purpose, with capacity and room feature context.'),
('Illustrative findings', 'The generated sample ranks Computer Science highest at 16,444 combined uses; R101 has the most bookings at 1,306. These are results from synthetic inputs only.'),
('Operation', 'Start XAMPP MySQL and run `start_dashboard.ps1`; open http://localhost:8501.')]),
('Security and privacy', 'The folder contains reporting roles and privacy-preserving SQL views in `07_Security_Documentation/03_create_reporting_roles.sql`. A DBA must apply it and provision named accounts.', [
('Roles', 'The script defines analyst and department-head roles and aggregate and department-scoped views. The dashboard authenticates with individual MariaDB accounts. A read-only library_admin account has all-department reporting access, while eight department accounts are restricted to their assigned department. Initial credentials are stored in the ignored .dashboard_users.local file. The dashboard admin is not a database DBA.'),
('Student data', 'The natural student ID remains in dim_student for ETL joins. It is not exposed by dashboard charts. Pseudonymous identifiers can still be re-identified when joined with external data.'),
('Deployment', 'The Streamlit app authenticates dashboard users with individual read-only MariaDB accounts and applies department-scoped views. Keep credentials in the ignored .dashboard_users.local file. Use separate DBA and ETL accounts; do not share root credentials. Keep MariaDB local-only; remote access needs TLS and network restrictions. Use encrypted storage for backups.'),
('Audit boundary', 'ETL logs are not a database access audit trail. A MariaDB audit facility and TLS have not been configured or verified in this local demo.')]),
('Backup, recovery, scalability', 'The recovery plan documents logical backups and an isolated restore check. Store backups outside the live project and protect them according to institutional policy.', [
('Backup', 'Use a dedicated backup account and timestamped XAMPP mysqldump. Limit file permissions and keep dumps out of source control.'),
('Restore', 'Restore to an empty or isolated target. Verify row counts, foreign keys, latest ETL status, and sample analytics. Record backup ID, elapsed time, and data loss window.'),
('Scale', 'Possible next steps include scheduled ingestion, source watermarks, managed secrets, query monitoring, and partitioning only after workload measurement. Model new branches with a location dimension.'),
('Evidence', 'The procedure is documented, but no timed disaster recovery exercise is claimed. Perform and record one before asserting tested recovery.')]),
('Deployment and operations', 'This is a local workstation demo. XAMPP MariaDB and Streamlit must both be running on the same computer.', [
('Setup', 'Follow `03_Database_Files/README.md` for schema setup and `run_etl.ps1` for a full initial load. Do not drop an existing warehouse casually.'),
('Dashboard', 'Run `start_dashboard.ps1`, then open http://localhost:8501. Stop the terminal process with Ctrl+C. Keep MySQL started in XAMPP.'),
('Refresh', 'Back up approved new files, run incremental ETL, then inspect loaded/rejected totals. Full mode intentionally reloads facts.'),
('Compatibility', 'The local engine was observed as MariaDB 10.11. SQL scripts target MySQL 8+/MariaDB 10.5+. Confirm compatibility before moving to another machine.')]),
('Validation and acceptance', 'The full ETL completed locally and the analytics SQL package executed successfully against MariaDB 10.11. The dashboard should be reloaded after the latest code changes.', [
('Evidence', 'The database run log and metrics record the successful load and fact totals. The SQL package executed without a client error.'),
('Demo checklist', 'Start XAMPP, check the latest ETL status, sign in to the dashboard, demonstrate year and quarter filters, inspect the role-specific views, run analytics, and verify a backup in an isolated restore environment.'),
('Presentation', 'Capture genuine dashboard and SQL-client screenshots on the group machine. Do not use mockups as live screenshots.'),
('Pending team work', 'Insert actual member names/contributions and confirm that the instructor accepts the generated transaction CSV for the MySQL-source requirement.')]),
('Risks, remaining work, and operator runbook', 'A local demo is not a production deployment, and not every institutional control has been independently audited.', [
('Limitations', 'Synthetic data; no live circulation connector; no refresh scheduler; no restore timing evidence; no audit plugin or TLS verification; no production identity provider.'),
('Measure interpretation', 'Loans count transactions, downloads sum a source count, and bookings count reservations. Their sum is not a count of unique users.'),
('Team decisions', 'Assign the scenario roles, fill the contribution report from actual work, confirm access boundaries, select backup retention, and verify claims against evidence.'),
('Status', 'Major technical drafts are supplied. Team placeholders, screenshots, live-source mismatch, and security/recovery deployment steps require review before the group can truthfully mark every criterion complete.'),
('ETL', 'Run `.\\run_etl.ps1 -Mode full` for a deliberate initial rebuild, or `-Mode incremental` after adding events. Back up source files first.'),
('Dashboard', 'Start XAMPP MySQL and run `.\\start_dashboard.ps1`; visit http://localhost:8501.'),
('Artifacts', 'DDL/setup: 03_Database_Files. ETL/quality: 04_ETL_Files. Queries: 05_Analytics_Package. Dashboard: 06_Dashboards. Security/recovery: 07_Security_Documentation. Source files: 09_Source_Data.'),
('Scenario', 'Data Mining and Data Warehousing Project Scenario, FA1 Group Work, dated 1 December 2026. Required submission includes design, presentation, database, ETL, analytics, dashboard, security, guide, source, and team contribution artifacts.')]),
]

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name='CoverX', parent=styles['Title'], fontSize=24, leading=29, textColor=colors.HexColor('#183153'), alignment=1, spaceAfter=12))
styles.add(ParagraphStyle(name='HeadX', parent=styles['Heading1'], fontSize=16, leading=20, textColor=colors.HexColor('#183153'), spaceAfter=8))
styles.add(ParagraphStyle(name='LeadX', parent=styles['BodyText'], fontSize=10, leading=14, textColor=colors.HexColor('#40546b'), spaceAfter=9))
styles.add(ParagraphStyle(name='BodyX', parent=styles['BodyText'], fontSize=8.8, leading=12, spaceAfter=6))
styles.add(ParagraphStyle(name='SubX', parent=styles['Heading3'], fontSize=10, leading=12, textColor=colors.HexColor('#137c8b'), spaceBefore=4, spaceAfter=2))

def footer(canvas, doc):
    canvas.saveState(); w,h=A4
    canvas.setStrokeColor(colors.HexColor('#d9e1ea')); canvas.line(17*mm,15*mm,w-17*mm,15*mm)
    canvas.setFont('Helvetica',8); canvas.setFillColor(colors.HexColor('#66758a'))
    canvas.drawString(17*mm,10*mm,'University Library Analytics | Group00')
    canvas.drawRightString(w-17*mm,10*mm,f'Page {doc.page}'); canvas.restoreState()

story=[]
for ix,(heading,lead,sections) in enumerate(PAGES):
    if ix: story.append(PageBreak())
    if ix==0:
        story += [Spacer(1,34*mm),Paragraph('UNIVERSITY LIBRARY<br/>ANALYTICS',styles['CoverX']),
                  Paragraph('Data Warehouse Design Document',styles['Heading2']),Spacer(1,8*mm),
                  Paragraph('FA1 GROUP WORK | GROUP00',styles['LeadX']),Paragraph(lead,styles['BodyX']),Spacer(1,12*mm),
                  Paragraph('<b>Architecture:</b> Bottom-up dimensional fact constellation<br/><b>Database:</b> MariaDB 10.11 via XAMPP<br/><b>Reporting:</b> SQL and Streamlit<br/><b>Data:</b> Synthetic demonstration records',styles['BodyX']),Spacer(1,43*mm),
                  Paragraph('Submission draft — team review required',styles['LeadX'])]
        continue
    story += [Paragraph(heading,styles['HeadX']),Paragraph(lead,styles['LeadX'])]
    for sub,body in sections:
        safe=body.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')
        story += [Paragraph(sub,styles['SubX']),Paragraph(safe,styles['BodyX'])]
    if ix==5:
        rows=[['Table','Purpose / grain'],['fact_book_loans','One accepted checkout'],['fact_digital_downloads','One digital source row'],['fact_room_bookings','One accepted reservation'],['dim_date / dim_department','Conformed calendar and department'],['dim_student / dim_resource','Borrowers and physical/digital resources'],['dim_room / dim_time_slot / dim_user_type','Service descriptors'],['stg_* / etl_*_log','Raw loads and process records']]
        t=Table(rows,colWidths=[50*mm,105*mm],repeatRows=1)
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#183153')),('TEXTCOLOR',(0,0),(-1,0),colors.white),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),8),('GRID',(0,0),(-1,-1),.35,colors.HexColor('#cbd5e1')),('VALIGN',(0,0),(-1,-1),'TOP'),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#f3f6fa')]),('LEFTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4)]))
        story += [Spacer(1,3),t]

SimpleDocTemplate(str(ROOT/'01_Design_Document.pdf'),pagesize=A4,rightMargin=17*mm,leftMargin=17*mm,topMargin=16*mm,bottomMargin=21*mm,title='University Library Analytics Design Document',author='Group00').build(story,onFirstPage=footer,onLaterPages=footer)

slide_data=[
('University Library Analytics','FA1 Data Mining & Data Warehousing | Group00 — replace names before presenting','1 min'),
('The reporting problem','Three independent services create manual reconciliation, inconsistent figures, slow reporting, and limited historical analysis.','1.5 min'),
('Project mission','Integrate sources; clean data; build dimensional analytics; demonstrate dashboards, quality controls, security, and recovery.','1.5 min'),
('Solution overview','Source extracts → staging → pandas ETL → MariaDB dimensional warehouse → SQL and Streamlit reporting.','1.5 min'),
('Sources and lineage','Transactions CSV plus catalog/student master; digital Excel workbook; room booking CSV. The records are generated synthetic examples.','1.5 min'),
('Architecture','Bottom-up Kimball-style model with four logical tiers; MariaDB on XAMPP; batch load preserves historical facts.','1.5 min'),
('Fact constellation','Three grains: checkout event, digital source row, room reservation. Shared date and department; separate service dimensions.','2 min'),
('ETL lifecycle','Extract and stage; parse source dates; standardize labels; validate types/ranges; load dimensions then facts; record run/errors.','2 min'),
('Data quality','Resolve label variants; remove duplicates; validate IDs/counts/durations; preserve valid NULLs; map walk-ins to UNKNOWN.','2 min'),
('Latest warehouse state',f"Current facts: {after.get('fact_book_loans')} loans, {after.get('fact_digital_downloads')} digital rows, {after.get('fact_room_bookings')} bookings. The latest metrics file records {sum(loaded.values()):,} new rows loaded; check etl_run_log for full versus incremental history.",'1.5 min'),
('Analytics and OLAP','16 labeled SQL sections cover ranking, trends, drill-down, roll-up, slice, dice, pivot, correlation, anomaly checks, and trend extrapolation.','2 min'),
('Executive view','Monthly KPIs and multiyear trends. Emphasize that loans, downloads, and bookings measure different types of activity.','1.5 min'),
('Department view','Compare departments for one month and inspect the digital resource-type pivot.','1.5 min'),
('Operations view','Inspect time-slot, weekday, room, purpose, capacity, features, and booked hours.','1.5 min'),
('Sample findings','Generated data ranks Computer Science first at 16,444 combined uses; R101 has 1,306 bookings. Descriptive results do not prove causation.','1.5 min'),
('Privacy and access','Reporting roles, aggregate views, department mapping, and pseudonymous references are provided. Protect natural student IDs and use least privilege.','2 min'),
('Recovery and scale','Timestamped backups, isolated restore verification, retention, and future scheduling/monitoring options. A restore test still needs evidence.','1.5 min'),
('Live demo and close','Open localhost:8501, sign in with a department account to show its restricted view, then use the admin account to demonstrate all departments and the quarter filter. Finish with ETL logs, limitations, and team decisions.','2 min'),
]
prs=Presentation(); prs.slide_width=Inches(13.333); prs.slide_height=Inches(7.5)
navy=RGBColor(24,49,83); teal=RGBColor(19,124,139); ink=RGBColor(35,48,63)
for i,(title,body,dur) in enumerate(slide_data):
    slide=prs.slides.add_slide(prs.slide_layouts[6]); bg=slide.background.fill; bg.solid(); bg.fore_color.rgb=RGBColor(245,248,251) if i%2 else RGBColor(255,255,255)
    bar=slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,0,0,Inches(.22),prs.slide_height); bar.fill.solid(); bar.fill.fore_color.rgb=teal; bar.line.fill.background()
    box=slide.shapes.add_textbox(Inches(.85), Inches(.65), Inches(11.6), Inches(1.1)); p=box.text_frame.paragraphs[0]; p.text=title; p.font.name='Aptos Display'; p.font.size=Pt(30 if i==0 else 28); p.font.bold=True; p.font.color.rgb=navy
    box=slide.shapes.add_textbox(Inches(1), Inches(2), Inches(11.1), Inches(3.8)); box.text_frame.word_wrap=True; box.text_frame.vertical_anchor=MSO_ANCHOR.TOP; p=box.text_frame.paragraphs[0]; p.text=body; p.font.name='Aptos'; p.font.size=Pt(22 if i==0 else 21); p.font.color.rgb=ink
    line=slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(1), Inches(6.25), Inches(11.1), Inches(.035)); line.fill.solid(); line.fill.fore_color.rgb=teal; line.line.fill.background()
    foot=slide.shapes.add_textbox(Inches(1), Inches(6.45), Inches(11.2), Inches(.35)).text_frame.paragraphs[0]; foot.text=f'GROUP00 | UNIVERSITY LIBRARY ANALYTICS                                      {i+1:02d} / {len(slide_data)} | {dur}'; foot.font.name='Aptos'; foot.font.size=Pt(10); foot.font.color.rgb=RGBColor(90,108,127)
prs.save(ROOT/'02_Final_Presentation.pptx')
notes=['# Presentation speaker notes (30-minute target)','','Timings total approximately 30 minutes. Add genuine screenshots from the group machine and replace member-name placeholders.']
for i,(title,body,dur) in enumerate(slide_data,1): notes += ['',f'## Slide {i}: {title} ({dur})','',body,'','Presenter cue: connect this point to the live artifact; do not claim production controls or real institutional findings.']
(ROOT/'02_Presentation_Speaker_Notes.md').write_text('\n'.join(notes)+'\n',encoding='utf-8')

cs=[Spacer(1,12*mm),Paragraph('TEAM CONTRIBUTION REPORT',styles['CoverX']),Paragraph('Group00 | University Library Analytics',styles['LeadX']),Paragraph('FILL-IN TEMPLATE — enter actual names, completed work, and evidence. This report does not infer individual contributions.',styles['BodyX'])]
for h,b in [('Member 1 — Data architect / database designer','Name: _______________________________<br/><br/>Actual completed tasks: ______________________________________________<br/><br/>Evidence (files, commits, screenshots): _______________________________<br/><br/>Challenges and lessons: ______________________________________________'),('Member 2 — ETL specialist / data quality manager','Name: _______________________________<br/><br/>Actual completed tasks: ______________________________________________<br/><br/>Evidence (files, commits, screenshots): _______________________________<br/><br/>Challenges and lessons: ______________________________________________'),('Member 3 — Analytics / reporting / security lead','Name: _______________________________<br/><br/>Actual completed tasks: ______________________________________________<br/><br/>Evidence (files, commits, screenshots): _______________________________<br/><br/>Challenges and lessons: ______________________________________________'),('Shared work and approval','Reviews, integration, and presentation contributions: ___________________<br/><br/>Confirmed group number: _____________  Date: __________________________<br/><br/>Each member should review and approve their entry before submission.')]: cs += [Spacer(1,5*mm),Paragraph(h,styles['HeadX']),Paragraph(b,styles['BodyX'])]
SimpleDocTemplate(str(ROOT/'10_Team_Contribution_Report.pdf'),pagesize=A4,rightMargin=19*mm,leftMargin=19*mm,topMargin=18*mm,bottomMargin=20*mm,title='Team Contribution Report').build(cs,onFirstPage=footer)

(ROOT/'SUBMISSION_CHECKLIST.md').write_text('''# Group00 submission checklist\n\n- [x] 15-page design document draft: `01_Design_Document.pdf`\n- [x] Presentation deck draft and timed notes: `02_Final_Presentation.pptx`, `02_Presentation_Speaker_Notes.md`\n- [x] Database DDL and setup: `03_Database_Files/`\n- [x] ETL, metrics, quality report, and error log: `04_ETL_Files/`\n- [x] 16 labeled SQL analysis sections and results: `05_Analytics_Package/`\n- [x] Three dashboard views and guide: `06_Dashboards/`\n- [x] Reporting roles/views, policy, and recovery documentation: `07_Security_Documentation/`\n- [x] Diagrams and user guide: `08_Documentation/`\n- [x] Generated sample data: `09_Source_Data/`\n- [ ] Fill and approve `10_Team_Contribution_Report.pdf` with actual names, work, evidence.\n- [ ] Add genuine dashboard/database screenshots to the presentation.\n- [ ] Confirm the instructor accepts generated CSV transactions for the scenario’s MySQL lending source.\n- [ ] Apply reporting-role SQL, create users/mappings, and verify permissions before claiming deployment.\n- [ ] Perform and document a restore exercise before claiming tested recovery.\n- [ ] Confirm Group00 is the right group identifier.\n\nAll sample-data findings are synthetic and must not be represented as real university usage.\n''',encoding='utf-8')
print(f"Created 15-page design draft and {len(slide_data)}-slide presentation draft.")

def plain_text_pdf(title, content, target):
    """Paginate command output and markdown as a readable monospaced appendix."""
    c=canvas.Canvas(str(target),pagesize=A4); width,height=A4; c.setTitle(title)
    max_width,font_size=width-34*mm,7.4; y=height-20*mm
    c.setFont('Helvetica-Bold',15); c.setFillColor(colors.HexColor('#183153')); c.drawString(17*mm,y,title); y-=11*mm
    c.setFont('Courier',font_size); c.setFillColor(colors.HexColor('#263445'))
    for raw in content.splitlines():
        current=''; wrapped=[]
        for word in raw.expandtabs(2).split(' '):
            candidate=(current+' '+word).strip()
            if current and stringWidth(candidate,'Courier',font_size)>max_width: wrapped.append(current); current=word
            else: current=candidate
        wrapped.append(current)
        for part in wrapped:
            if y<17*mm:
                c.setFont('Helvetica',7.5); c.setFillColor(colors.HexColor('#66758a')); c.drawString(17*mm,9*mm,'University Library Analytics | Group00')
                c.showPage(); y=height-16*mm; c.setFont('Courier',font_size); c.setFillColor(colors.HexColor('#263445'))
            c.drawString(17*mm,y,part[:180]); y-=3.35*mm
    c.setFont('Helvetica',7.5); c.setFillColor(colors.HexColor('#66758a')); c.drawString(17*mm,9*mm,'University Library Analytics | Group00'); c.save()

plain_text_pdf('Data Quality Report',quality,ROOT/'04_ETL_Files'/'data_quality_report.pdf')
plain_text_pdf('Transformation Rules',(ROOT/'04_ETL_Files'/'transformation_rules.md').read_text(encoding='utf-8'),ROOT/'04_ETL_Files'/'transformation_rules.pdf')
plain_text_pdf('OLAP Operations Demonstration',(ROOT/'05_Analytics_Package'/'olap_operations_demo.md').read_text(encoding='utf-8'),ROOT/'05_Analytics_Package'/'olap_operations_demo.pdf')
for filename in ['RBAC_policy.md','security_implementation.md','backup_recovery_plan.md']:
    source=ROOT/'07_Security_Documentation'/filename
    plain_text_pdf(source.stem.replace('_',' ').title(),source.read_text(encoding='utf-8'),source.with_suffix('.pdf'))
plain_text_pdf('Dashboard Guide',(ROOT/'06_Dashboards'/'dashboard_guide.md').read_text(encoding='utf-8'),ROOT/'06_Dashboards'/'dashboard_guide.pdf')
query_output=ROOT/'05_Analytics_Package'/'query_results.txt'
if query_output.exists(): plain_text_pdf('Analytics Query Results',query_output.read_text(encoding='utf-8',errors='replace'),ROOT/'05_Analytics_Package'/'query_results.pdf')

guide_pages=[
('Start here','Start MySQL in XAMPP. In PowerShell, change to Group00_LibraryDW and run start_dashboard.ps1. Open http://localhost:8501. Keep the terminal open; press Ctrl+C to stop.'),
('What the dashboard measures','Loans count accepted checkouts. Digital downloads sum source DownloadCount values. Room bookings count accepted reservations. These units differ; their sum is not unique people.'),
('Executive view','Use the month selector. The KPI row summarizes the selected month. The trend compares monthly totals across loaded history. A single digital row can represent multiple downloads.'),
('Department view','Compare service activity by standardized department. The table includes per-service counts and a simple activity sum. The digital resource pivot breaks counts out by resource type.'),
('Operations view','Inspect booking counts by slot, room, weekday, and purpose. Room details include capacity, projector/whiteboard availability, and booked hours.'),
('Interpret room demand','Popularity alone does not show utilization per seat. Compare capacity and booking duration before proposing a room change. Purpose is the category entered in the source.'),
('Change the time period','Choose another month in the sidebar to filter all three views. Refresh the browser after ETL so the app reads current warehouse values.'),
('Refresh source data','Back up inputs before editing 09_Source_Data. Run run_etl.ps1 -Mode incremental for additions. Full mode clears and reloads fact tables; use it only for an intentional rebuild.'),
('Troubleshooting','If connection fails, start XAMPP MySQL and check DB_HOST/PORT/USER/PASS/NAME. For empty facts inspect etl_run_log, etl_metrics.json, and error_log_sample.txt. Port 8501 may be occupied.'),
('Privacy and interpretation','Records are synthetic. Do not present findings as real usage. Charts omit student IDs. Digital records have no student IDs, so individual cross-service links are unavailable. This is a local demonstration.')]
guide=[]
for i,(heading,body) in enumerate(guide_pages):
    if i: guide.append(PageBreak())
    guide += [Paragraph('USER GUIDE' if i==0 else heading,styles['CoverX'] if i==0 else styles['HeadX'])]
    if i==0: guide += [Paragraph('University Library Analytics | Group00',styles['LeadX']),Paragraph(heading,styles['SubX'])]
    guide += [Spacer(1,5*mm),Paragraph(body,styles['BodyX']),Spacer(1,8*mm),Paragraph(f'Page {i+1} of 10 | Local guide for the demonstration dashboard',styles['BodyX'])]
SimpleDocTemplate(str(ROOT/'08_Documentation'/'08_User_Guide.pdf'),pagesize=A4,rightMargin=19*mm,leftMargin=19*mm,topMargin=20*mm,bottomMargin=20*mm,title='University Library Analytics User Guide').build(guide,onFirstPage=footer,onLaterPages=footer)
shutil.copyfile(ROOT/'08_Documentation'/'08_User_Guide.pdf',ROOT/'08_User_Guide.pdf')
