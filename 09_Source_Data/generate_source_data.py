"""
Generates synthetic source data for the University Library Analytics warehouse.
Reproducible (fixed seed). Injects the data quality issues listed in the brief:
  - inconsistent department names, resource types, room numbers, time slots
  - mixed date formats, numbers stored as text (with commas)
  - NULL ReturnDate / StudentID / Duration_Minutes / Department
  - exact, logical and near duplicates
  - a few invalid values (return before checkout, negative counts, bad hours)

Run:  python generate_source_data.py
Outputs (same folder): book_transactions.csv, digital_usage.xlsx,
                       room_bookings.csv, student_master.csv, books_catalog.csv
"""
import os
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
OUT = os.path.dirname(os.path.abspath(__file__))

START, END = pd.Timestamp("2023-01-01"), pd.Timestamp("2024-12-31")
DAYS = pd.date_range(START, END)

# ---------------------------------------------------------------- reference
DEPTS = {  # canonical -> (variants, size weight, book weight, digital weight)
    "Computer Science":    (["CS", "Computer Science", "CompSci"],            0.18, 0.7, 1.6),
    "Engineering":         (["ENG", "Engineering", "Engr"],                    0.20, 1.0, 1.3),
    "Business":            (["BUS", "Business", "Business Admin"],             0.16, 0.9, 0.8),
    "Medicine":            (["MED", "Medicine", "Medical Sciences"],           0.12, 1.2, 1.4),
    "Education":           (["EDU", "Education", "Educ"],                      0.10, 1.1, 0.6),
    "Law":                 (["LAW", "Law", "Legal Studies"],                   0.08, 1.4, 0.9),
    "Arts and Humanities": (["ARTS", "Arts & Humanities", "Arts and Humanities"], 0.09, 1.5, 0.5),
    "Natural Sciences":    (["SCI", "Natural Sciences", "Nat Sci"],            0.07, 1.0, 1.1),
}
CANON = list(DEPTS)
SIZE_W = np.array([DEPTS[d][1] for d in CANON]); SIZE_W /= SIZE_W.sum()

MONTH_F = {1: .6, 2: 1.0, 3: 1.1, 4: 1.1, 5: 1.2, 6: .5, 7: .3, 8: .5, 9: 1.0, 10: 1.1, 11: 1.2, 12: .5}
DOW_F = {0: 1, 1: 1, 2: 1, 3: 1, 4: .9, 5: .4, 6: .05}  # Mon..Sun


def day_weights(trend_start, trend_slope, dow=True):
    idx = np.arange(len(DAYS))
    months = idx / 30.4
    w = np.array([MONTH_F[d.month] * (DOW_F[d.dayofweek] if dow else 1) for d in DAYS])
    w = w * np.maximum(trend_start + trend_slope * months, 0.05)
    return w / w.sum()


def fmt_date(d, style):
    return {
        "iso": d.strftime("%Y-%m-%d"),
        "us": d.strftime("%m/%d/%Y"),
        "dmy_mon": d.strftime("%d-%b-%Y"),
        "mon_long": d.strftime("%b %d, %Y"),
        "ydm": d.strftime("%Y-%d-%m"),   # the odd "2024-15-01" format
    }[style]


# ---------------------------------------------------------------- students
n_students = 400
dept_of = rng.choice(CANON, n_students, p=SIZE_W)
level = rng.choice(["Undergraduate", "Graduate"], n_students, p=[0.75, 0.25])
enrol = np.where(level == "Graduate", rng.choice([2022, 2023, 2024], n_students),
                 rng.choice([2021, 2022, 2023, 2024], n_students))
seq = np.arange(1, n_students + 1)
students = pd.DataFrame({
    "StudentID": [f"STU-{y}-{s:03d}" for y, s in zip(enrol, seq)],
    "Department": dept_of, "StudentLevel": level, "EnrollmentYear": enrol,
})
students.to_csv(f"{OUT}/student_master.csv", index=False)

# ---------------------------------------------------------------- catalog
subjects = {
    "Computer Science": ["Algorithms", "Databases", "Operating Systems", "Machine Learning", "Networks", "Software Engineering"],
    "Engineering": ["Thermodynamics", "Circuit Analysis", "Structural Design", "Fluid Mechanics", "Control Systems"],
    "Business": ["Accounting", "Marketing", "Corporate Finance", "Operations Management", "Entrepreneurship"],
    "Medicine": ["Anatomy", "Pharmacology", "Pathology", "Public Health", "Physiology"],
    "Education": ["Pedagogy", "Curriculum Design", "Child Development", "Assessment"],
    "Law": ["Contract Law", "Constitutional Law", "Criminal Law", "Property Law"],
    "Arts and Humanities": ["World History", "Philosophy", "Linguistics", "Modern Literature"],
    "Natural Sciences": ["Organic Chemistry", "Genetics", "Ecology", "Quantum Physics"],
}
cats = ["Textbook", "Reference", "Fiction", "Non-Fiction"]
books = []
for i in range(150):
    d = CANON[i % len(CANON)]
    subj = rng.choice(subjects[d])
    cat = rng.choice(cats, p=[0.45, 0.2, 0.2, 0.15])
    prefix = {"Textbook": "Fundamentals of", "Reference": "Handbook of",
              "Fiction": "Tales of", "Non-Fiction": "Understanding"}[cat]
    isbn = f"978-{rng.integers(0, 2):d}{rng.integers(10**8, 10**9 - 1):09d}"
    books.append((isbn, f"{prefix} {subj} (Vol. {i // 20 + 1}, Ed. {i + 1})", cat))  # unique title
catalog = pd.DataFrame(books, columns=["BookISBN", "Title", "BookCategory"]).drop_duplicates("BookISBN")
catalog.to_csv(f"{OUT}/books_catalog.csv", index=False)
book_pop = rng.pareto(1.5, len(catalog)) + 0.3  # a few very popular titles
book_pop /= book_pop.sum()

# ================================================================ SOURCE 1: books
N_BOOK = 9000
dates = rng.choice(DAYS, N_BOOK, p=day_weights(1.0, -0.018))
dates = pd.to_datetime(dates)
stu_w = np.array([DEPTS[d][2] for d in students.Department]); stu_w = stu_w / stu_w.sum()
stu_idx = rng.choice(n_students, N_BOOK, p=stu_w)
book_idx = rng.choice(len(catalog), N_BOOK, p=book_pop)
base_days = {"Textbook": 28, "Reference": 7, "Fiction": 18, "Non-Fiction": 21}
rows = []
for i in range(N_BOOK):
    s = students.iloc[stu_idx[i]]; b = catalog.iloc[book_idx[i]]
    co = dates[i]
    dur = max(1, int(rng.gamma(4, base_days[b.BookCategory] / 4)))
    # likelihood a book is not (yet) returned
    p_null = 0.80 if co > pd.Timestamp("2024-11-20") else 0.13
    ret = None if rng.random() < p_null else co + pd.Timedelta(days=dur)
    if ret is not None and rng.random() < 0.004:      # invalid: return before checkout
        ret = co - pd.Timedelta(days=int(rng.integers(1, 10)))
    style = "iso" if co.year == 2024 else rng.choice(["us", "dmy_mon"])
    dept = rng.choice(DEPTS[s.Department][0])
    if rng.random() < 0.03:
        dept = None
    rows.append([1001 + i, s.StudentID, b.BookISBN, fmt_date(co, style),
                 None if ret is None else fmt_date(ret, style), dept, b.BookCategory])
bk = pd.DataFrame(rows, columns=["TransactionID", "StudentID", "BookISBN", "CheckoutDate",
                                 "ReturnDate", "Department", "BookCategory"])
# exact duplicates (same TransactionID twice) ~1%
bk = pd.concat([bk, bk.sample(int(0.01 * N_BOOK), random_state=1)])
# logical duplicates (same student/book/date, new TransactionID) ~0.5%
ld = bk.drop_duplicates("TransactionID").sample(int(0.005 * N_BOOK), random_state=2).copy()
ld["TransactionID"] = np.arange(bk.TransactionID.max() + 1, bk.TransactionID.max() + 1 + len(ld))
bk = pd.concat([bk, ld]).sample(frac=1, random_state=3).reset_index(drop=True)
bk.to_csv(f"{OUT}/book_transactions.csv", index=False)

# ================================================================ SOURCE 2: digital
N_DIG = 6000
ddates = pd.to_datetime(rng.choice(DAYS, N_DIG, p=day_weights(0.7, 0.03, dow=False)))
# anomaly: system outage 7-13 Oct 2024 -> almost no downloads recorded
outage = (ddates >= "2024-10-07") & (ddates <= "2024-10-13")
keep = ~outage | (rng.random(N_DIG) < 0.05)
ddates = ddates[keep]; n = len(ddates)

journals = [f"Journal of {s}" for d in CANON for s in subjects[d][:3]]
ebooks = [f"{t}" for t in catalog.Title.sample(60, random_state=5)]
articles = [f"{s} Review Article {k}" for d in CANON for s in subjects[d][:2] for k in (1, 2, 3)]
rtype_p = np.where(ddates.year == 2024, 0.0, 0.0)  # placeholder to keep array API simple
rtype = rng.choice(["E-book", "Journal", "Article"], n, p=[0.35, 0.40, 0.25])
title = [rng.choice({"E-book": ebooks, "Journal": journals, "Article": articles}[r]) for r in rtype]
utype = rng.choice(["Student", "Grad Student", "Faculty", "Staff"], n, p=[0.55, 0.2, 0.17, 0.08])
fac_canon = rng.choice(CANON, n, p=np.array([DEPTS[d][3] * DEPTS[d][1] for d in CANON]) /
                       sum(DEPTS[d][3] * DEPTS[d][1] for d in CANON))
fac = [rng.choice(DEPTS[f][0]) for f in fac_canon]
cnt = np.minimum(rng.geometric(0.15, n), 60)
rtype_dirty = [r if rng.random() > 0.15 else rng.choice({"E-book": ["e-Book", "E-Book", "ebook"],
               "Journal": ["journal", "JOURNAL"], "Article": ["article", "ARTICLE"]}[r]) for r in rtype]
dur_min = np.where(rtype == "Article", rng.integers(5, 40, n), rng.integers(15, 180, n)).astype(object)
p_null_dur = np.where(ddates.year == 2023, 0.45, 0.08)
dur_min[rng.random(n) < p_null_dur] = None

def sheet_name(d):
    return "2023" if d.year == 2023 else ("2024_H1" if d.month <= 6 else "2024_H2")
sheet_style = {"2023": "us", "2024_H1": "ydm", "2024_H2": "mon_long"}
dg = pd.DataFrame({
    "Date": [fmt_date(d, sheet_style[sheet_name(d)]) for d in ddates],
    "UserType": utype, "ResourceType": rtype_dirty,
    "ResourceTitle": title,        # ADDED column (not in the brief) so 'top journals' is answerable
    "Faculty": fac, "DownloadCount": cnt, "Duration_Minutes": dur_min,
    "_sheet": [sheet_name(d) for d in ddates],
})
# DownloadCount as text with commas for large values, a few invalid negatives
big = dg.sample(10, random_state=12).index            # bulk/aggregated rows with thousands separators
dg.loc[big, "DownloadCount"] = rng.integers(1000, 1100, len(big))
dg["DownloadCount"] = [f"{int(c):,}" if int(c) >= 1000 else str(c) for c in dg.DownloadCount]
bad = dg.sample(6, random_state=9).index
dg.loc[bad, "DownloadCount"] = "-1"
dg = pd.concat([dg, dg.sample(30, random_state=4)])  # a few exact duplicate rows
with pd.ExcelWriter(f"{OUT}/digital_usage.xlsx", engine="openpyxl") as xw:
    for sh in ["2023", "2024_H1", "2024_H2"]:
        part = dg[dg._sheet == sh].drop(columns="_sheet").sort_index(kind="stable")
        part.to_excel(xw, sheet_name=sh, index=False)

# ================================================================ SOURCE 3: rooms
ROOMS = [f"R{n}" for n in range(101, 111)]
room_w = np.array([1.6, 1.4, 1.2, 1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.3]); room_w /= room_w.sum()
N_ROOM = 9500
rdates = pd.to_datetime(rng.choice(DAYS, N_ROOM, p=day_weights(1.0, 0.0)))
closed = (rdates >= "2024-03-18") & (rdates <= "2024-03-22")  # anomaly: renovation week
rdates = rdates[~closed]; n = len(rdates)
slots = [("8AM-10AM", .10), ("10AM-12PM", .17), ("12PM-2PM", .18), ("2PM-4PM", .26), ("4PM-6PM", .17), ("6PM-8PM", .07)]
slot_labels = [s for s, _ in slots]; slot_p = np.array([p for _, p in slots]) / sum(p for _, p in slots)
slot = rng.choice(slot_labels, n, p=slot_p)
vague = {"8AM-10AM": ["Morning", "AM"], "10AM-12PM": ["Morning", "AM"],
         "12PM-2PM": ["Afternoon", "PM"], "2PM-4PM": ["Afternoon", "PM"],
         "4PM-6PM": ["Evening"], "6PM-8PM": ["Evening"]}
slot_dirty = [rng.choice(vague[s]) if rng.random() < 0.30 else s for s in slot]
room = rng.choice(ROOMS, n, p=room_w)
_ok = ~pd.DataFrame({"r": room, "d": rdates, "s": slot}).duplicated().values   # a room can't be booked twice
rdates, slot, room, slot_dirty = rdates[_ok], slot[_ok], room[_ok], np.array(slot_dirty, dtype=object)[_ok]
n = len(rdates)
room_dirty = [r if x < .5 else (f"R-{r[1:]}" if x < .8 else f"Room{r[1:]}") for r, x in zip(room, rng.random(n))]
purpose = rng.choice(["Study", "Group Project", "Meeting"], n, p=[0.45, 0.4, 0.15])
hours = np.where(purpose == "Group Project", rng.choice([2.0, 2.0, 3.0, 3.5], n),
                 np.where(purpose == "Meeting", rng.choice([1.0, 1.0, 2.0], n), rng.choice([1.0, 2.0, 2.0, 3.0], n)))
sid = students.StudentID.values[rng.choice(n_students, n)].astype(object)
sid[rng.random(n) < 0.08] = None
rb = pd.DataFrame({
    "BookingID": 5001 + np.arange(n), "RoomNumber": room_dirty,
    "BookingDate": [fmt_date(d, rng.choice(["iso", "dmy_mon"])) for d in rdates],
    "TimeSlot": slot_dirty, "StudentID": sid,
    "DurationHours": [f"{h:.1f}" for h in hours], "Purpose": purpose,
})
bad = rb.sample(8, random_state=11).index
rb.loc[bad[:4], "DurationHours"] = "abc"; rb.loc[bad[4:], "DurationHours"] = "-1.0"
rb = pd.concat([rb, rb.sample(int(0.01 * n), random_state=6)])           # exact duplicates
nd = rb.drop_duplicates("BookingID").sample(int(0.01 * n), random_state=7).copy()  # near duplicates
nd["BookingID"] = np.arange(rb.BookingID.max() + 1, rb.BookingID.max() + 1 + len(nd))
nd["DurationHours"] = nd["DurationHours"]  # same booking re-entered with new ID
rb = pd.concat([rb, nd]).sample(frac=1, random_state=8).reset_index(drop=True)
rb.to_csv(f"{OUT}/room_bookings.csv", index=False)

print("book_transactions:", len(bk), "| digital rows:", len(dg), "| room_bookings:", len(rb),
      "| students:", len(students), "| catalog:", len(catalog))
