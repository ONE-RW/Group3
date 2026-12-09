# Transformation rules

| # | Source | Field | Rule | Action on failure |
|---|---|---|---|---|
| T1 | all | Department / Faculty | trim, lower-case, look up in `dim_department_alias` | unmatched -> 'Unknown' (flagged) |
| T2 | books | Department NULL | look up the student's department in student master | 'Unknown' if student missing |
| T3 | books | CheckoutDate/ReturnDate | try `YYYY-MM-DD`, `MM/DD/YYYY`, `DD-Mon-YYYY` | checkout unparseable: reject; return unparseable: NULL + flag |
| T4 | books | ReturnDate < CheckoutDate or > 365 days | keep loan, set ReturnDate NULL | flagged |
| T5 | books | TransactionID repeated | keep first | reject rest |
| T6 | books | same student + ISBN + checkout date | keep lowest TransactionID | reject rest |
| T7 | books | ISBN not in catalog | cannot link to a resource | reject |
| T8 | digital | Date | format fixed per sheet: 2023=`MM/DD/YYYY`, 2024_H1=`YYYY-DD-MM`, 2024_H2=`Mon DD, YYYY` | reject |
| T9 | digital | ResourceType | trim, lower-case, map (e-book/ebook -> E-book; journal; article) | reject |
| T10 | digital | DownloadCount | strip commas, cast INT, must be >= 0 | reject |
| T11 | digital | Duration_Minutes NULL | keep NULL, set `duration_missing=1` (no imputation, to avoid inventing data) | - |
| T12 | digital | identical rows | keep first | reject rest |
| T13 | rooms | RoomNumber | extract 3 digits -> `R###` (R101 / R-101 / Room101) | unknown room: reject |
| T14 | rooms | TimeSlot | map to 6 two-hour blocks, or Morning/Afternoon/Evening (unspecified) | reject |
| T15 | rooms | DurationHours | numeric, > 0 and <= 8 | reject |
| T16 | rooms | StudentID NULL | map to 'UNKNOWN' student, `is_walk_in=1` | - |
| T17 | rooms | BookingID repeated | keep first | reject rest |
| T18 | rooms | same room+date+slot+student+hours, new ID | keep lowest BookingID | reject rest |
| T19 | rooms | same room+date+exact slot, different student | keep both | flagged as possible double booking |
