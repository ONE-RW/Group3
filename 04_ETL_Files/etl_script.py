"""
University Library Analytics - ETL pipeline (ETL: transform in Python, then load)

Stages
  1. EXTRACT   read the 3 sources (+ student master, book catalog) as raw text -> staging tables
  2. TRANSFORM clean / standardize / de-duplicate / validate with pandas
  3. LOAD      dimensions first, then the three fact tables
  4. REPORT    data-quality metrics (before/after) + error log + run log

Usage
  python etl_script.py --mode full           # truncate facts + reload everything
  python etl_script.py --mode incremental    # only rows not already in the warehouse

Connection settings come from environment variables (never hard-code passwords):
  DB_HOST (127.0.0.1)  DB_PORT (3306)  DB_USER (root)  DB_PASS ("")  DB_NAME (library_dw)
  SOURCE_DIR (../09_Source_Data)
"""
import argparse
import json
import os
import re
import sys
from urllib.parse import quote_plus
from datetime import datetime

import pandas as pd
from sqlalchemy import create_engine, text

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.environ.get("SOURCE_DIR", os.path.join(HERE, "..", "09_Source_Data"))

# ----------------------------------------------------------------- cleansing rules
DATE_FORMATS = {
    "books":   ["%Y-%m-%d", "%m/%d/%Y", "%d-%b-%Y"],      # slash dates are US style MM/DD/YYYY
    "rooms":   ["%Y-%m-%d", "%d-%b-%Y"],
    # digital: format is fixed per workbook sheet (the sheets were exported by different tools)
    "digital": {"2023": ["%m/%d/%Y"], "2024_H1": ["%Y-%d-%m"], "2024_H2": ["%b %d, %Y"]},
}
RESOURCE_TYPE_MAP = {"e-book": "E-book", "ebook": "E-book", "journal": "Journal", "article": "Article"}
SLOT_MAP = {  # lower-case raw value -> standard slot label
    "8am-10am": "08:00-10:00", "10am-12pm": "10:00-12:00", "12pm-2pm": "12:00-14:00",
    "2pm-4pm": "14:00-16:00", "4pm-6pm": "16:00-18:00", "6pm-8pm": "18:00-20:00",
    "morning": "Morning (unspecified)", "am": "Morning (unspecified)",
    "afternoon": "Afternoon (unspecified)", "pm": "Afternoon (unspecified)",
    "evening": "Evening (unspecified)",
}
MAX_LOAN_DAYS = 365          # plausibility range for a loan
MAX_ROOM_HOURS = 8.0         # a booking can't exceed a day's opening hours


class ErrorLog:
    """Collects rejected / fixed / flagged rows; flushed to etl_error_log + a text file."""
    def __init__(self):
        self.rows = []

    def add(self, source, key, rule, severity, detail=""):
        self.rows.append((source, None if key is None else str(key), rule, severity, detail[:500]))

    def add_many(self, source, keys, rule, severity, detail=""):
        for k in keys:
            self.add(source, k, rule, severity, detail)

    def summary(self):
        df = pd.DataFrame(self.rows, columns=["source", "key", "rule", "severity", "detail"])
        return df.groupby(["source", "rule", "severity"]).size().reset_index(name="rows")


def parse_dates(series, formats):
    """Try each format in turn; unparseable -> NaT."""
    out = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    todo = series.notna()
    for fmt in formats:
        parsed = pd.to_datetime(series[todo], format=fmt, errors="coerce")
        hit = parsed.notna()
        out.loc[parsed.index[hit]] = parsed[hit]
        todo = todo & out.isna()
        if not todo.any():
            break
    return out


def norm(s):
    return s.astype("string").str.strip()


# ----------------------------------------------------------------- pipeline
def connect():
    url = "mysql+pymysql://{u}:{p}@{h}:{port}/{d}?charset=utf8mb4".format(
        u=quote_plus(os.environ.get("DB_USER", "root")), p=quote_plus(os.environ.get("DB_PASS", "")),
        h=os.environ.get("DB_HOST", "127.0.0.1"), port=os.environ.get("DB_PORT", "3306"),
        d=os.environ.get("DB_NAME", "library_dw"))
    return create_engine(url, pool_pre_ping=True)


def extract(eng, metrics):
    """Source -> staging (all text). Returns raw DataFrames for before-metrics."""
    bk = pd.read_csv(f"{SRC}/book_transactions.csv", dtype=str, keep_default_na=False, na_values=[""])
    rb = pd.read_csv(f"{SRC}/room_bookings.csv", dtype=str, keep_default_na=False, na_values=[""])
    sheets = pd.read_excel(f"{SRC}/digital_usage.xlsx", sheet_name=None, dtype=str)
    dg = pd.concat([df.assign(SourceSheet=name) for name, df in sheets.items()], ignore_index=True)
    sm = pd.read_csv(f"{SRC}/student_master.csv", dtype=str)
    cat = pd.read_csv(f"{SRC}/books_catalog.csv", dtype=str)
    with eng.begin() as c:
        for t in ["stg_book_transactions", "stg_digital_usage", "stg_room_bookings",
                  "stg_student_master", "stg_books_catalog"]:
            c.execute(text(f"TRUNCATE TABLE {t}"))
    bk.to_sql("stg_book_transactions", eng, if_exists="append", index=False, chunksize=2000)
    dg.to_sql("stg_digital_usage", eng, if_exists="append", index=False, chunksize=2000)
    rb.to_sql("stg_room_bookings", eng, if_exists="append", index=False, chunksize=2000)
    sm.to_sql("stg_student_master", eng, if_exists="append", index=False)
    cat.to_sql("stg_books_catalog", eng, if_exists="append", index=False)
    metrics["rows_extracted"] = {"book_transactions": len(bk), "digital_usage": len(dg),
                                 "room_bookings": len(rb)}
    return bk, dg, rb, sm, cat


def before_metrics(bk, dg, rb, m):
    b = {}
    b["book_transactions"] = {
        "rows": len(bk),
        "exact_duplicate_ids": int(bk.duplicated("TransactionID").sum()),
        "distinct_department_spellings": int(bk.Department.nunique()),
        "null_return_date_pct": round(bk.ReturnDate.isna().mean() * 100, 1),
        "null_department_pct": round(bk.Department.isna().mean() * 100, 1),
        "non_iso_checkout_dates": int((~bk.CheckoutDate.str.match(r"^\d{4}-\d{2}-\d{2}$", na=False)).sum()),
    }
    b["digital_usage"] = {
        "rows": len(dg),
        "exact_duplicate_rows": int(dg.duplicated().sum()),
        "distinct_faculty_spellings": int(dg.Faculty.nunique()),
        "distinct_resource_type_spellings": int(dg.ResourceType.nunique()),
        "null_duration_pct": round(dg.Duration_Minutes.isna().mean() * 100, 1),
        "non_iso_dates": int((~dg.Date.str.match(r"^\d{4}-\d{2}-\d{2}$", na=False)).sum()),
        "counts_with_commas": int(dg.DownloadCount.str.contains(",", na=False).sum()),
    }
    b["room_bookings"] = {
        "rows": len(rb),
        "exact_duplicate_ids": int(rb.duplicated("BookingID").sum()),
        "distinct_room_spellings": int(rb.RoomNumber.nunique()),
        "distinct_timeslot_spellings": int(rb.TimeSlot.nunique()),
        "null_student_pct": round(rb.StudentID.isna().mean() * 100, 1),
        "non_iso_dates": int((~rb.BookingDate.str.match(r"^\d{4}-\d{2}-\d{2}$", na=False)).sum()),
    }
    m["before"] = b


def load_dimensions(eng, err, sm, cat, dg):
    with eng.begin() as c:
        alias = pd.read_sql("SELECT alias, department_key FROM dim_department_alias", c)
        dept = pd.read_sql("SELECT department_key, department_name FROM dim_department", c)
    alias_map = dict(zip(alias.alias, alias.department_key))
    unknown_dept = int(dept.loc[dept.department_name == "Unknown", "department_key"].iloc[0])

    # --- students (from master; department standardized through the alias table)
    s = sm.copy()
    s["department_key"] = norm(s.Department).str.lower().map(alias_map).fillna(unknown_dept).astype(int)
    s["student_level"] = s.StudentLevel.where(s.StudentLevel.isin(["Undergraduate", "Graduate"]), "Unknown")
    s = s.rename(columns={"StudentID": "student_id", "EnrollmentYear": "enrollment_year"})
    s = s.drop_duplicates("student_id")
    existing = pd.read_sql("SELECT student_id FROM dim_student", eng).student_id
    new = s[~s.student_id.isin(existing)][["student_id", "department_key", "student_level", "enrollment_year"]]
    new.to_sql("dim_student", eng, if_exists="append", index=False)

    # --- resources: physical books from the catalog
    books = cat.rename(columns={"Title": "title", "BookISBN": "isbn", "BookCategory": "book_category"})
    books = books.assign(resource_type="Book", format="Physical")[
        ["resource_type", "format", "title", "isbn", "book_category"]]
    # digital resources discovered in the (cleaned) digital file
    d = dg[["ResourceType", "ResourceTitle"]].dropna().copy()
    d["resource_type"] = norm(d.ResourceType).str.lower().map(RESOURCE_TYPE_MAP)
    d = d.dropna(subset=["resource_type"]).rename(columns={"ResourceTitle": "title"})
    d = d.drop_duplicates(["resource_type", "title"]).assign(format="Digital", isbn=None, book_category=None)
    res = pd.concat([books, d[["resource_type", "format", "title", "isbn", "book_category"]]])
    ex = pd.read_sql("SELECT resource_type, title FROM dim_resource", eng)
    key = res.resource_type + "|" + res.title
    res = res[~key.isin(ex.resource_type + "|" + ex.title)].drop_duplicates(["resource_type", "title"])
    res.to_sql("dim_resource", eng, if_exists="append", index=False)
    return alias_map, unknown_dept


def dim_lookup(eng, sql, k, v):
    df = pd.read_sql(sql, eng)
    return dict(zip(df[k], df[v]))


def etl_books(eng, bk, err, alias_map, unknown_dept, incremental):
    src = "book_transactions"
    df = bk.copy()
    df["TransactionID"] = pd.to_numeric(df.TransactionID, errors="coerce")
    bad = df.TransactionID.isna()
    err.add_many(src, df.loc[bad, "TransactionID"], "invalid_transaction_id", "REJECTED")
    df = df[~bad]

    # 1) exact duplicates
    dup = df.duplicated("TransactionID", keep="first")
    err.add_many(src, df.loc[dup, "TransactionID"].astype(int), "exact_duplicate_transaction_id", "REJECTED",
                 "same TransactionID appeared more than once")
    df = df[~dup].copy()

    # 2) dates -> ISO
    df["checkout"] = parse_dates(df.CheckoutDate, DATE_FORMATS["books"])
    df["ret"] = parse_dates(df.ReturnDate, DATE_FORMATS["books"])
    bad = df.checkout.isna()
    err.add_many(src, df.loc[bad, "TransactionID"].astype(int), "unparseable_checkout_date", "REJECTED")
    df = df[~bad].copy()
    bad_ret = df.ReturnDate.notna() & df.ret.isna()
    err.add_many(src, df.loc[bad_ret, "TransactionID"].astype(int), "unparseable_return_date", "FLAGGED",
                 "return date set to NULL")
    # return before checkout / implausible duration -> keep loan, null the return, flag it
    inv = df.ret.notna() & ((df.ret < df.checkout) | ((df.ret - df.checkout).dt.days > MAX_LOAN_DAYS))
    err.add_many(src, df.loc[inv, "TransactionID"].astype(int), "return_before_checkout_or_implausible", "FLAGGED",
                 "ReturnDate set to NULL (treated as not returned)")
    df.loc[inv | bad_ret, "ret"] = pd.NaT

    # 3) logical duplicates: same student + book + checkout date -> keep lowest TransactionID
    df = df.sort_values("TransactionID")
    ld = df.duplicated(["StudentID", "BookISBN", "checkout"], keep="first")
    err.add_many(src, df.loc[ld, "TransactionID"].astype(int), "logical_duplicate", "REJECTED",
                 "same student, book and checkout date as an earlier transaction")
    df = df[~ld].copy()

    # 4) students & departments
    stu = dim_lookup(eng, "SELECT student_id, student_key, department_key FROM dim_student", "student_id", "student_key")
    stu_dept = dim_lookup(eng, "SELECT student_id, student_key, department_key FROM dim_student", "student_id", "department_key")
    unk_student = stu["UNKNOWN"]
    df["student_key"] = norm(df.StudentID).map(stu)
    miss = df.student_key.isna()
    err.add_many(src, df.loc[miss, "TransactionID"].astype(int), "student_not_in_master", "FLAGGED",
                 "mapped to UNKNOWN student")
    df["student_key"] = df.student_key.fillna(unk_student).astype(int)
    df["department_key"] = norm(df.Department).str.lower().map(alias_map)
    nodept = df.department_key.isna()
    # missing department -> look it up from the student master (spec: "Lookup from student master data")
    df.loc[nodept, "department_key"] = norm(df.loc[nodept, "StudentID"]).map(stu_dept)
    err.add_many(src, df.loc[nodept, "TransactionID"].astype(int), "missing_department_filled_from_master", "FIXED")
    df["department_key"] = df.department_key.fillna(unknown_dept).astype(int)

    # 5) resource (ISBN -> dim_resource); unknown ISBN rejected (cannot analyse an unknown book)
    iso = dim_lookup(eng, "SELECT isbn, resource_key FROM dim_resource WHERE resource_type='Book'", "isbn", "resource_key")
    df["resource_key"] = norm(df.BookISBN).map(iso)
    bad = df.resource_key.isna()
    err.add_many(src, df.loc[bad, "TransactionID"].astype(int), "unknown_isbn", "REJECTED")
    df = df[~bad].copy()

    # 6) build fact rows
    df["checkout_date_key"] = df.checkout.dt.strftime("%Y%m%d").astype(int)
    df["return_date_key"] = df.ret.dt.strftime("%Y%m%d").astype("Int64")
    df.loc[df.ret.isna(), "return_date_key"] = pd.NA
    df["loan_duration_days"] = (df.ret - df.checkout).dt.days.astype("Int64")
    df["is_returned"] = df.ret.notna().astype(int)
    fact = df.rename(columns={"TransactionID": "transaction_id"})[
        ["transaction_id", "checkout_date_key", "return_date_key", "student_key", "department_key",
         "resource_key", "loan_duration_days", "is_returned"]]
    fact = fact.astype({"transaction_id": int})
    if incremental:
        have = pd.read_sql("SELECT transaction_id FROM fact_book_loans", eng).transaction_id
        fact = fact[~fact.transaction_id.isin(have)]
    fact.to_sql("fact_book_loans", eng, if_exists="append", index=False, chunksize=2000)
    return len(fact)


def etl_digital(eng, dg, err, alias_map, unknown_dept, incremental):
    src = "digital_usage"
    df = dg.copy()
    df["_row"] = df.index + 2  # approx. row reference
    # 1) exact duplicate rows
    cols = ["SourceSheet", "Date", "UserType", "ResourceType", "ResourceTitle", "Faculty",
            "DownloadCount", "Duration_Minutes"]
    dup = df.duplicated(cols, keep="first")
    err.add_many(src, df.loc[dup, "_row"], "exact_duplicate_row", "REJECTED")
    df = df[~dup].copy()
    # 2) dates per sheet format
    df["d"] = pd.NaT
    for sheet, fmts in DATE_FORMATS["digital"].items():
        m = df.SourceSheet == sheet
        df.loc[m, "d"] = parse_dates(df.loc[m, "Date"], fmts)
    df["d"] = pd.to_datetime(df.d)
    bad = df.d.isna()
    err.add_many(src, df.loc[bad, "_row"], "unparseable_date", "REJECTED")
    df = df[~bad].copy()
    # 3) resource type, count, duration
    df["resource_type"] = norm(df.ResourceType).str.lower().map(RESOURCE_TYPE_MAP)
    bad = df.resource_type.isna()
    err.add_many(src, df.loc[bad, "_row"], "unknown_resource_type", "REJECTED")
    df = df[~bad].copy()
    df["download_count"] = pd.to_numeric(df.DownloadCount.str.replace(",", "", regex=False), errors="coerce")
    bad = df.download_count.isna() | (df.download_count < 0)
    err.add_many(src, df.loc[bad, "_row"], "invalid_download_count", "REJECTED", "negative or non-numeric")
    df = df[~bad].copy()
    df["duration_minutes"] = pd.to_numeric(df.Duration_Minutes, errors="coerce")
    df["duration_missing"] = df.duration_minutes.isna().astype(int)  # flagged, NOT imputed
    # 4) dims
    df["department_key"] = norm(df.Faculty).str.lower().map(alias_map)
    nod = df.department_key.isna()
    err.add_many(src, df.loc[nod, "_row"], "unknown_faculty", "FLAGGED", "mapped to Unknown department")
    df["department_key"] = df.department_key.fillna(unknown_dept).astype(int)
    ut = dim_lookup(eng, "SELECT user_type, user_type_key FROM dim_user_type", "user_type", "user_type_key")
    df["user_type_key"] = norm(df.UserType).map(ut)
    bad = df.user_type_key.isna()
    err.add_many(src, df.loc[bad, "_row"], "unknown_user_type", "REJECTED")
    df = df[~bad].copy()
    rk = pd.read_sql("SELECT resource_key, resource_type, title FROM dim_resource WHERE format='Digital'", eng)
    df = df.merge(rk, how="left", left_on=["resource_type", "ResourceTitle"], right_on=["resource_type", "title"])
    bad = df.resource_key.isna()
    err.add_many(src, df.loc[bad, "_row"], "resource_not_in_dimension", "REJECTED")
    df = df[~bad].copy()
    df["date_key"] = df.d.dt.strftime("%Y%m%d").astype(int)
    fact = df[["date_key", "user_type_key", "department_key", "resource_key", "download_count",
               "duration_minutes", "duration_missing"]].copy()
    if incremental and not fact.empty:
        # Use the complete row as the natural event fingerprint so late-arriving
        # records are accepted without reloading existing rows.
        existing = pd.read_sql("SELECT date_key,user_type_key,department_key,resource_key,download_count,"
                               "duration_minutes,duration_missing FROM fact_digital_downloads", eng)
        keys = ["date_key", "user_type_key", "department_key", "resource_key", "download_count",
                "duration_minutes", "duration_missing"]
        fact = fact.merge(existing.drop_duplicates(), on=keys, how="left", indicator=True)
        fact = fact.loc[fact._merge.eq("left_only"), keys]
    fact["download_count"] = fact.download_count.astype(int)
    fact["duration_minutes"] = fact.duration_minutes.astype("Int64")
    fact.to_sql("fact_digital_downloads", eng, if_exists="append", index=False, chunksize=2000)
    return len(fact)


def etl_rooms(eng, rb, err, unknown_dept, incremental):
    src = "room_bookings"
    df = rb.copy()
    df["BookingID"] = pd.to_numeric(df.BookingID, errors="coerce")
    bad = df.BookingID.isna()
    err.add_many(src, df.loc[bad, "BookingID"], "invalid_booking_id", "REJECTED")
    df = df[~bad].copy()
    dup = df.duplicated("BookingID", keep="first")
    err.add_many(src, df.loc[dup, "BookingID"].astype(int), "exact_duplicate_booking_id", "REJECTED")
    df = df[~dup].copy()
    # room number: R101 / R-101 / Room101 -> R101
    digits = norm(df.RoomNumber).str.extract(r"(\d{3})")[0]
    df["room_number"] = "R" + digits
    rooms = dim_lookup(eng, "SELECT room_number, room_key FROM dim_room", "room_number", "room_key")
    df["room_key"] = df.room_number.map(rooms)
    bad = df.room_key.isna()
    err.add_many(src, df.loc[bad, "BookingID"].astype(int), "unknown_room", "REJECTED")
    df = df[~bad].copy()
    # date
    df["d"] = parse_dates(df.BookingDate, DATE_FORMATS["rooms"])
    bad = df.d.isna()
    err.add_many(src, df.loc[bad, "BookingID"].astype(int), "unparseable_date", "REJECTED")
    df = df[~bad].copy()
    # time slot
    df["slot_label"] = norm(df.TimeSlot).str.lower().map(SLOT_MAP)
    slots = dim_lookup(eng, "SELECT slot_label, time_slot_key FROM dim_time_slot", "slot_label", "time_slot_key")
    df["time_slot_key"] = df.slot_label.map(slots)
    bad = df.time_slot_key.isna()
    err.add_many(src, df.loc[bad, "BookingID"].astype(int), "unknown_time_slot", "REJECTED")
    df = df[~bad].copy()
    # duration
    df["duration_hours"] = pd.to_numeric(df.DurationHours, errors="coerce")
    bad = df.duration_hours.isna() | (df.duration_hours <= 0) | (df.duration_hours > MAX_ROOM_HOURS)
    err.add_many(src, df.loc[bad, "BookingID"].astype(int), "invalid_duration_hours", "REJECTED",
                 "non-numeric, <=0 or > 8h")
    df = df[~bad].copy()
    # near duplicates: same room/date/slot/student/hours entered again with a new ID (known students only)
    df = df.sort_values("BookingID")
    known = df.StudentID.notna()
    nd = known & df.duplicated(["room_key", "d", "time_slot_key", "StudentID", "duration_hours"], keep="first")
    err.add_many(src, df.loc[nd, "BookingID"].astype(int), "near_duplicate_booking", "REJECTED",
                 "same room, date, slot, student and duration as an earlier booking")
    df = df[~nd].copy()
    # a room can only be booked once per date+slot (double booking by different people -> flag, keep both)
    dbl = df.duplicated(["room_key", "d", "time_slot_key"], keep=False) & df.time_slot_key.isin(
        [v for k, v in slots.items() if "unspecified" not in k])
    err.add_many(src, df.loc[dbl, "BookingID"].astype(int), "possible_double_booking", "FLAGGED",
                 "same room/date/slot booked more than once")
    # students
    stu = pd.read_sql("SELECT student_id, student_key, department_key FROM dim_student", eng)
    smap, dmap = dict(zip(stu.student_id, stu.student_key)), dict(zip(stu.student_id, stu.department_key))
    df["is_walk_in"] = df.StudentID.isna().astype(int)
    df["student_key"] = norm(df.StudentID).map(smap)
    notmaster = df.StudentID.notna() & df.student_key.isna()
    err.add_many(src, df.loc[notmaster, "BookingID"].astype(int), "student_not_in_master", "FLAGGED")
    df["department_key"] = norm(df.StudentID).map(dmap)
    df["student_key"] = df.student_key.fillna(smap["UNKNOWN"]).astype(int)
    df["department_key"] = df.department_key.fillna(unknown_dept).astype(int)
    df["purpose"] = norm(df.Purpose).str.title().replace({"Group project": "Group Project"})
    bad = ~df.purpose.isin(["Study", "Group Project", "Meeting"])
    err.add_many(src, df.loc[bad, "BookingID"].astype(int), "unknown_purpose", "REJECTED")
    df = df[~bad].copy()
    df["date_key"] = df.d.dt.strftime("%Y%m%d").astype(int)
    fact = df.rename(columns={"BookingID": "booking_id"})[
        ["booking_id", "date_key", "time_slot_key", "room_key", "student_key", "department_key",
         "purpose", "duration_hours", "is_walk_in"]].astype({"booking_id": int})
    if incremental:
        have = pd.read_sql("SELECT booking_id FROM fact_room_bookings", eng).booking_id
        fact = fact[~fact.booking_id.isin(have)]
    fact.to_sql("fact_room_bookings", eng, if_exists="append", index=False, chunksize=2000)
    return len(fact)


def after_metrics(eng, m):
    q = lambda s: int(pd.read_sql(s, eng).iloc[0, 0])
    m["after"] = {
        "fact_book_loans": q("SELECT COUNT(*) FROM fact_book_loans"),
        "fact_digital_downloads": q("SELECT COUNT(*) FROM fact_digital_downloads"),
        "fact_room_bookings": q("SELECT COUNT(*) FROM fact_room_bookings"),
        "duplicate_transaction_ids": q("SELECT COUNT(*)-COUNT(DISTINCT transaction_id) FROM fact_book_loans"),
        "duplicate_booking_ids": q("SELECT COUNT(*)-COUNT(DISTINCT booking_id) FROM fact_room_bookings"),
        "distinct_departments_in_facts": q(
            "SELECT COUNT(DISTINCT department_key) FROM (SELECT department_key FROM fact_book_loans UNION "
            "SELECT department_key FROM fact_digital_downloads UNION SELECT department_key FROM fact_room_bookings) x"),
        "distinct_resource_types": q("SELECT COUNT(DISTINCT resource_type) FROM dim_resource"),
        "distinct_room_numbers": q("SELECT COUNT(*) FROM dim_room"),
        "null_return_date_pct": float(pd.read_sql(
            "SELECT ROUND(100*AVG(return_date_key IS NULL),1) FROM fact_book_loans", eng).iloc[0, 0]),
        "unknown_department_rows": q(
            "SELECT (SELECT COUNT(*) FROM fact_book_loans f JOIN dim_department d USING(department_key) WHERE d.department_name='Unknown')"
            "+(SELECT COUNT(*) FROM fact_digital_downloads f JOIN dim_department d USING(department_key) WHERE d.department_name='Unknown')"
            "+(SELECT COUNT(*) FROM fact_room_bookings f JOIN dim_department d USING(department_key) WHERE d.department_name='Unknown')"),
        "walk_in_bookings": q("SELECT COUNT(*) FROM fact_room_bookings WHERE is_walk_in=1"),
        "orphan_fk_loans": q("SELECT COUNT(*) FROM fact_book_loans f LEFT JOIN dim_student s USING(student_key) WHERE s.student_key IS NULL"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["full", "incremental"], default="full")
    args = ap.parse_args()
    inc = args.mode == "incremental"
    eng = connect()
    err, metrics = ErrorLog(), {}
    started = datetime.now()
    with eng.begin() as c:
        run_id = c.execute(text("INSERT INTO etl_run_log (started_at, load_type, status) VALUES (:s, :t, 'RUNNING')"),
                           {"s": started, "t": args.mode.upper()}).lastrowid
    try:
        if not inc:   # full load: clear facts and loggers, keep static dims
            with eng.begin() as c:
                c.execute(text("SET FOREIGN_KEY_CHECKS=0"))
                for t in ["fact_book_loans", "fact_digital_downloads", "fact_room_bookings"]:
                    c.execute(text(f"TRUNCATE TABLE {t}"))
                c.execute(text("TRUNCATE TABLE etl_error_log"))
                c.execute(text("SET FOREIGN_KEY_CHECKS=1"))
        bk, dg, rb, sm, cat = extract(eng, metrics)
        before_metrics(bk, dg, rb, metrics)
        alias_map, unknown_dept = load_dimensions(eng, err, sm, cat, dg)
        n1 = etl_books(eng, bk, err, alias_map, unknown_dept, inc)
        n2 = etl_digital(eng, dg, err, alias_map, unknown_dept, inc)
        n3 = etl_rooms(eng, rb, err, unknown_dept, inc)
        after_metrics(eng, metrics)
        # persist error log
        if err.rows:
            pd.DataFrame(err.rows, columns=["source_name", "source_key", "rule_name", "severity", "detail"]
                         ).assign(run_id=run_id).to_sql("etl_error_log", eng, if_exists="append", index=False, chunksize=2000)
        loaded = n1 + n2 + n3
        rejected = sum(1 for r in err.rows if r[3] == "REJECTED")
        with eng.begin() as c:
            c.execute(text("UPDATE etl_run_log SET finished_at=:f, rows_extracted=:e, rows_loaded=:l, "
                           "rows_rejected=:r, status='SUCCESS' WHERE run_id=:i"),
                      {"f": datetime.now(), "e": sum(metrics["rows_extracted"].values()),
                       "l": loaded, "r": rejected, "i": run_id})
        metrics["rows_loaded"] = {"fact_book_loans": n1, "fact_digital_downloads": n2, "fact_room_bookings": n3}
        metrics["rejected_rows"] = rejected
        metrics["error_summary"] = err.summary().to_dict("records")
        out = os.path.join(HERE, "etl_metrics.json")
        json.dump(metrics, open(out, "w"), indent=2, default=str)
        # human-readable error log sample (first 15 per rule)
        with open(os.path.join(HERE, "error_log_sample.txt"), "w") as f:
            f.write(f"ETL run {run_id} ({args.mode}) at {started:%Y-%m-%d %H:%M:%S}\n")
            f.write("source | key | rule | severity | detail\n" + "-" * 90 + "\n")
            e = pd.DataFrame(err.rows, columns=["source", "key", "rule", "severity", "detail"])
            for _, g in e.groupby("rule"):
                for r in g.head(5).itertuples(index=False):
                    f.write(f"{r.source} | {r.key} | {r.rule} | {r.severity} | {r.detail}\n")
            f.write("\nTotals per rule\n" + err.summary().to_string(index=False) + "\n")
        print(f"ETL OK ({args.mode}): loaded {loaded} fact rows, rejected {rejected}, flagged/fixed "
              f"{len(err.rows) - rejected}. Metrics -> {out}")
    except Exception as ex:   # failure handling: mark run FAILED, keep staging for diagnosis, exit non-zero
        with eng.begin() as c:
            c.execute(text("UPDATE etl_run_log SET finished_at=:f, status='FAILED' WHERE run_id=:i"),
                      {"f": datetime.now(), "i": run_id})
        print("ETL FAILED:", repr(ex), file=sys.stderr)
        raise


if __name__ == "__main__":
    main()
