"""Library analytics dashboard with OLAP periods and accessible ECharts."""
import os
from urllib.parse import quote_plus

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text


def make_user_engine(username, password):
    user = quote_plus(username)
    password = quote_plus(password)
    host = os.getenv("DB_HOST", "127.0.0.1")
    port = os.getenv("DB_PORT", "3306")
    database = os.getenv("DB_NAME", "library_dw")
    return create_engine(
        f"mysql+pymysql://{user}:{password}@{host}:{port}/{database}?charset=utf8mb4",
        pool_pre_ping=True,
    )


def active_engine():
    return st.session_state["dashboard_db_engine"]


def sign_in():
    st.write("")
    st.caption(":material/local_library:  UNIVERSITY LIBRARY  ·  ANALYTICS PORTAL")
    welcome, login = st.columns([1.05, 1], gap="large", vertical_alignment="center")
    with welcome:
        st.title("Library insights, all in one place.", anchor=False)
        st.write("Explore circulation, digital resources, and study spaces with clear, up-to-date reporting.")
        st.write("")
        st.markdown(":material/verified_user: **Private department access**")
        st.caption("Your account determines which department data you can view.")
        st.markdown(":material/monitoring: **One connected view of library activity**")
        st.caption("Loans  ·  Digital downloads  ·  Room bookings")

    with login, st.container(border=True):
        st.subheader("Welcome back")
        st.caption("Sign in with the account provided to you.")
        with st.form("dashboard_login"):
            username = st.text_input("Username", autocomplete="username", key="login_username")
            password = st.text_input("Password", type="password", autocomplete="current-password", key="login_password")
            submitted = st.form_submit_button("Sign in", type="primary", width="stretch")
        if submitted:
            candidate = None
            try:
                normalized_username = username.strip().lower()
                candidate = make_user_engine(normalized_username, password)
                with candidate.connect() as conn:
                    row = conn.execute(text("""SELECT db_username,account_type,department_key,department_name
                        FROM v_dashboard_identity""")).mappings().first()
                if not row or row["db_username"] != normalized_username:
                    raise ValueError("Dashboard access is not assigned to this account.")
                if row["account_type"] not in ("admin", "department"):
                    raise ValueError("This account has no dashboard role.")
                if row["account_type"] == "department" and not row["department_name"]:
                    raise ValueError("This account has no department assignment.")
                st.session_state["dashboard_db_engine"] = candidate
                st.session_state["dashboard_identity"] = dict(row)
                st.rerun()
            except Exception:
                if candidate is not None:
                    candidate.dispose()
                st.error("Sign-in failed. Check your username and password, or ask the administrator to check your access.")
        st.caption("Department views are restricted to your assigned department.")
    st.stop()


@st.cache_data(ttl=300, show_spinner="Loading library activityâ€¦")
def load_activity(username, is_admin):
    source = "v_analyst_daily_department_usage" if is_admin else "v_department_daily_usage"
    dept_key = "department_key" if is_admin else "NULL department_key"
    sql = f"""SELECT {dept_key},department_name,full_date,loans,downloads,bookings
        FROM {source} ORDER BY full_date"""
    with active_engine().connect() as conn:
        return pd.read_sql(text(sql), conn)


@st.cache_data(ttl=300, show_spinner="Loading room operationsâ€¦")
def load_room_operations(username, is_admin):
    source = "v_analyst_room_operations" if is_admin else "v_department_room_operations"
    sql = f"""SELECT department_key,department_name,full_date,day_name,slot_label,
        room_number,capacity,has_projector,has_whiteboard,purpose,bookings,booked_hours
        FROM {source} ORDER BY full_date"""
    with active_engine().connect() as conn:
        return pd.read_sql(text(sql), conn)


@st.cache_data(ttl=300)
def load_digital_resources(username, is_admin):
    source = "v_analyst_digital_resource_usage" if is_admin else "v_department_digital_usage"
    dept_key = "department_key" if is_admin else "NULL department_key"
    sql = f"""SELECT {dept_key},department_name,yyyy_mm,resource_type,downloads
        FROM {source}"""
    with active_engine().connect() as conn:
        return pd.read_sql(text(sql), conn)


@st.cache_data(ttl=300)
def load_resource_activity(username, is_admin):
    source = "v_analyst_resource_activity_daily" if is_admin else "v_department_resource_activity_daily"
    dept_key = "department_key" if is_admin else "NULL department_key"
    sql = f"""SELECT {dept_key},department_name,full_date,resource_type,title,
        book_category,loans,downloads FROM {source}"""
    with active_engine().connect() as conn:
        return pd.read_sql(text(sql), conn)


@st.cache_data(ttl=300)
def load_loan_efficiency(username, is_admin):
    source = "v_analyst_loan_efficiency_daily" if is_admin else "v_department_loan_efficiency_daily"
    dept_key = "department_key" if is_admin else "NULL department_key"
    sql = f"""SELECT {dept_key},department_name,full_date,book_category,
        duration_days_total,returned_loans FROM {source}"""
    with active_engine().connect() as conn:
        return pd.read_sql(text(sql), conn)


@st.cache_data(ttl=300)
def load_student_level(username, is_admin):
    source = "v_analyst_student_level_daily" if is_admin else "v_department_student_level_daily"
    dept_key = "department_key" if is_admin else "NULL department_key"
    sql = f"""SELECT {dept_key},department_name,full_date,student_group,
        loans,downloads,bookings FROM {source}"""
    with active_engine().connect() as conn:
        return pd.read_sql(text(sql), conn)


def apply_dimensions(frame, start, end, year_choice, quarter_choice, department):
    frame = frame.copy()
    frame["full_date"] = pd.to_datetime(frame["full_date"])
    frame = frame[frame.full_date.between(start, end)]
    if year_choice != "All years":
        frame = frame[frame.full_date.dt.year == int(year_choice)]
    if quarter_choice != "All quarters":
        frame = frame[frame.full_date.dt.quarter == int(quarter_choice[-1])]
    if department != "All departments":
        frame = frame[frame.department_name == department]
    return frame


def chart_option(data, *, kind="line", stack=False):
    series = []
    for name in ["loans", "downloads", "bookings"]:
        item = {"type": kind, "name": name.title(), "encode": {"x": "period", "y": name}}
        if kind == "line":
            item["smooth"] = True
            item["showSymbol"] = False
            if stack:
                item["areaStyle"] = {"opacity": 0.18}
        if kind == "bar" and stack:
            item["stack"] = "activity"
        series.append(item)
    return {
        "tooltip": {"trigger": "axis", "valueFormatter": "compact"},
        "legend": {"top": 4},
        "dataset": {"source": data},
        "grid": {"left": 58, "right": 24, "top": 52, "bottom": 64},
        "xAxis": {"type": "category", "axisLabel": {"hideOverlap": True}},
        "yAxis": {"type": "value", "name": "Activity count"},
        "dataZoom": [{"type": "inside"}, {"type": "slider", "height": 18, "bottom": 14}],
        "series": series,
    }


def grouped_bar(data, x, values, *, horizontal=False):
    series = [{"type": "bar", "name": col.replace("_", " ").title(),
               "encode": {"x": col if horizontal else x, "y": x if horizontal else col}}
              for col in values]
    option = {
        "tooltip": {"trigger": "axis", "valueFormatter": "compact"},
        "legend": {"top": 4}, "dataset": {"source": data},
        "grid": {"left": 76 if horizontal else 48, "right": 20, "top": 48, "bottom": 44},
        "xAxis": {"type": "value" if horizontal else "category"},
        "yAxis": {"type": "category" if horizontal else "value"},
        "series": series,
    }
    return option


def interval_labels(frame, granularity):
    dates = frame["full_date"]
    if granularity == "Daily":
        return dates.dt.strftime("%Y-%m-%d")
    if granularity == "Weekly":
        return dates.dt.to_period("W-SUN").map(lambda p: p.start_time.strftime("%Y-%m-%d"))
    if granularity == "Monthly":
        return dates.dt.strftime("%Y-%m")
    if granularity == "Quarterly":
        return dates.dt.to_period("Q").astype(str)
    return dates.dt.strftime("%Y")


def prepare_filters(activity, rooms, identity):
    activity = activity.copy()
    rooms = rooms.copy()
    activity["full_date"] = pd.to_datetime(activity["full_date"])
    rooms["full_date"] = pd.to_datetime(rooms["full_date"])
    first, last = activity["full_date"].min().date(), activity["full_date"].max().date()

    with st.sidebar:
        st.header("Explore the warehouse")
        years = sorted(activity["full_date"].dt.year.unique().tolist())
        year_choice = st.selectbox("Year", ["All years", *years], index=0)
        quarter_choice = st.selectbox("Quarter", ["All quarters", "Q1", "Q2", "Q3", "Q4"], index=0)
        granularity = st.selectbox("Time detail", ["Daily", "Weekly", "Monthly", "Quarterly", "Yearly"], index=2)
        if identity["account_type"] == "admin":
            department_options = ["All departments", *sorted(activity.department_name.dropna().unique())]
            department = st.selectbox("Department", department_options)
        else:
            department = identity["department_name"]
            st.caption(f"Department access: {department}")
        date_range = st.date_input("Date range", value=(first, last), min_value=first, max_value=last,
                                   key="date_range")
        st.divider()
        st.caption("All figures come from the loaded warehouse. The source records are synthetic.")

    if len(date_range) == 2:
        start, end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
    elif len(date_range) == 1:
        start = end = pd.Timestamp(date_range[0])
    else:
        start, end = pd.Timestamp(first), pd.Timestamp(last)
    selected = activity[activity.full_date.between(start, end)].copy()
    selected_rooms = rooms[rooms.full_date.between(start, end)].copy()
    if year_choice != "All years":
        selected = selected[selected.full_date.dt.year == int(year_choice)]
        selected_rooms = selected_rooms[selected_rooms.full_date.dt.year == int(year_choice)]
    if quarter_choice != "All quarters":
        quarter_num = int(quarter_choice[-1])
        selected = selected[selected.full_date.dt.quarter == quarter_num]
        selected_rooms = selected_rooms[selected_rooms.full_date.dt.quarter == quarter_num]
    if department != "All departments":
        selected = selected[selected.department_name == department]
        selected_rooms = selected_rooms[selected_rooms.department_name == department]
    return selected, selected_rooms, granularity, year_choice, quarter_choice, department, start, end


def render_heatmap(rooms):
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    preferred_slots = ["08:00-10:00", "10:00-12:00", "12:00-14:00", "14:00-16:00",
                       "16:00-18:00", "18:00-20:00", "Morning (unspecified)",
                       "Afternoon (unspecified)", "Evening (unspecified)"]
    present = set(rooms.slot_label.dropna().unique())
    slots = [slot for slot in preferred_slots if slot in present]
    if rooms.empty or not slots:
        st.info("No room bookings match the current filters.")
        return
    copy = rooms.copy()
    copy["day_index"] = copy["full_date"].dt.day_of_week
    slot_index = {slot: i for i, slot in enumerate(slots)}
    copy["slot_index"] = copy.slot_label.map(slot_index)
    grouped = copy.groupby(["slot_index", "day_index"], as_index=False).bookings.sum()
    cells = [[int(r.slot_index), int(r.day_index), int(r.bookings)] for r in grouped.itertuples()]
    max_value = int(grouped.bookings.max()) if not grouped.empty else 1
    st.echarts_chart({
        "tooltip": {"position": "top", "formatter": "{b}"},
        "grid": {"left": 128, "right": 28, "top": 24, "bottom": 78},
        "xAxis": {"type": "category", "data": slots, "splitArea": {"show": True},
                  "axisLabel": {"rotate": 25}},
        "yAxis": {"type": "category", "data": days, "inverse": True,
                  "splitArea": {"show": True}},
        "visualMap": {"min": 0, "max": max_value, "calculable": True,
                      "orient": "horizontal", "left": "center", "bottom": 2},
        "series": [{"name": "Bookings", "type": "heatmap", "data": cells,
                    "label": {"show": False}, "emphasis": {"itemStyle": {"shadowBlur": 8}}}],
    }, height=380, alt="Booking intensity by weekday and time slot; brighter cells are busier")


st.set_page_config(page_title="University Library Analytics", page_icon="\U0001F4DA", layout="wide")
identity = st.session_state.get("dashboard_identity")
if identity is None or "dashboard_db_engine" not in st.session_state:
    sign_in()

identity = st.session_state["dashboard_identity"]
username = identity["db_username"]
is_admin = identity["account_type"] == "admin"
with st.sidebar:
    with st.container(border=True):
        st.markdown(":material/account_circle: **YOUR ACCOUNT**")
        st.markdown(f"**{username}**")
        if is_admin:
            st.info("Administrator · all departments", icon=":material/admin_panel_settings:")
        else:
            st.info(f"{identity['department_name']} department", icon=":material/domain:")
        if st.button("Sign out", key="dashboard_sign_out", icon=":material/logout:", width="stretch"):
            st.session_state["dashboard_db_engine"].dispose()
            del st.session_state["dashboard_db_engine"]
            del st.session_state["dashboard_identity"]
            st.rerun()
    st.divider()

st.title("University Library Analytics", anchor=False)
st.caption("Library use across physical circulation, digital resources, and study spaces")

try:
    raw_activity = load_activity(username, is_admin)
    raw_rooms = load_room_operations(username, is_admin)
    raw_digital = load_digital_resources(username, is_admin)
    raw_resources = load_resource_activity(username, is_admin)
    raw_efficiency = load_loan_efficiency(username, is_admin)
    raw_student_level = load_student_level(username, is_admin)
    if raw_activity.empty:
        st.info("No warehouse activity is available. Load source data and refresh the dashboard.")
        st.stop()

    data, room_data, granularity, year_choice, quarter_choice, department, start, end = prepare_filters(raw_activity, raw_rooms, identity)
    resources = apply_dimensions(raw_resources, start, end, year_choice, quarter_choice, department)
    efficiency = apply_dimensions(raw_efficiency, start, end, year_choice, quarter_choice, department)
    student_level = apply_dimensions(raw_student_level, start, end, year_choice, quarter_choice, department)
    if data.empty:
        st.warning("No activity matches those filters. Widen the date range or choose another department.")
        st.stop()
    data["period"] = interval_labels(data, granularity)
    totals = data[["loans", "downloads", "bookings"]].sum()
    period_words = granularity.lower()

    with st.container(horizontal=True):
        st.metric("Physical loans", f"{int(totals.loans):,}", border=True,
                  help="Accepted physical checkout transactions in the selected period.")
        st.metric("Digital downloads", f"{int(totals.downloads):,}", border=True,
                  help="Sum of download counts; a source row can represent multiple downloads.")
        st.metric("Room bookings", f"{int(totals.bookings):,}", border=True,
                  help="Accepted room reservations in the selected period.")

    selected_view = st.segmented_control(
        "Dashboard view", ["Executive", "Departments", "Operations"],
        default="Executive", key="dashboard_view", label_visibility="collapsed",
    )
    filters = f"{year_choice} Â· {quarter_choice} Â· {department} Â· {period_words} view"
    st.caption(filters)

    if selected_view == "Executive":
        left, right = st.columns([1.65, 1], gap="large")
        with left, st.container(border=True):
            st.subheader(f"Usage trend by {period_words}")
            chart_mode = st.segmented_control("Trend chart", ["Line", "Area", "Bar"],
                                               default="Line", key="trend_chart_mode")
            trend = data.groupby("period", as_index=False)[["loans", "downloads", "bookings"]].sum()
            kind = {"Line": "line", "Area": "line", "Bar": "bar"}[chart_mode]
            st.echarts_chart(chart_option(trend, kind=kind, stack=chart_mode == "Area"),
                             height=360, alt=f"Library service activity trend by {period_words}")
            st.caption("Services use different units; compare each trend separately.")
        with right, st.container(border=True):
            st.subheader("Service activity mix")
            mix = pd.DataFrame({"service": ["Physical loans", "Digital downloads", "Room bookings"],
                                "count": [int(totals.loans), int(totals.downloads), int(totals.bookings)]})
            st.echarts_chart({"tooltip": {"trigger": "item", "valueFormatter": "compact"},
                              "legend": {"orient": "vertical", "left": "left"},
                              "dataset": {"source": mix},
                              "series": [{"type": "pie", "radius": ["42%", "70%"],
                                          "center": ["62%", "56%"], "encode": {"itemName": "service", "value": "count"},
                                          "label": {"show": True, "formatter": "{b}: {d}%"}}]},
                             height=360, alt="Share of recorded service activity by measure")
            st.caption("The pie compares activity counts, not unique people or equivalent units.")
        st.subheader("Period summary")
        summary = data.groupby("period", as_index=False)[["loans", "downloads", "bookings"]].sum()
        st.dataframe(summary, width="stretch", hide_index=True,
                     alt=f"Loan, download, and booking totals for each selected {period_words} interval")
        st.download_button("Download period summary", summary.to_csv(index=False),
                           file_name="library_activity_summary.csv", mime="text/csv")

    elif selected_view == "Departments":
        st.subheader("Which departments use the library most?")
        dept = data.groupby("department_name", as_index=False)[["loans", "downloads", "bookings"]].sum()
        dept["total_activity"] = dept[["loans", "downloads", "bookings"]].sum(axis=1)
        dept = dept.sort_values("total_activity", ascending=True)
        st.echarts_chart(grouped_bar(dept, "department_name", ["loans", "downloads", "bookings"], horizontal=True),
                         height=max(340, 58 + 42 * len(dept)),
                         alt="Department ranking with separate loan, download, and booking measures")
        digital = raw_digital.copy()
        digital["period_start"] = pd.to_datetime(digital["yyyy_mm"] + "-01")
        if year_choice != "All years":
            digital = digital[digital.period_start.dt.year == int(year_choice)]
        if quarter_choice != "All quarters":
            digital = digital[digital.period_start.dt.quarter == int(quarter_choice[-1])]
        if len(st.session_state.get("date_range", ())) == 2:
            start_filter, end_filter = st.session_state.date_range
            digital = digital[digital.period_start.between(pd.Timestamp(start_filter).replace(day=1), pd.Timestamp(end_filter).replace(day=1))]
        if department != "All departments":
            digital = digital[digital.department_name == department]
        resource = digital.groupby("resource_type", as_index=False).downloads.sum()
        left, right = st.columns([1, 1.2], gap="large")
        with left, st.container(border=True):
            st.subheader("Digital resources")
            if not resource.empty:
                st.echarts_chart({"tooltip": {"trigger": "item", "valueFormatter": "compact"},
                                  "legend": {"bottom": 0}, "dataset": {"source": resource},
                                  "series": [{"type": "pie", "radius": "68%",
                                              "encode": {"itemName": "resource_type", "value": "downloads"},
                                              "label": {"formatter": "{b}: {d}%"}}]},
                                 height=330, alt="Digital downloads split by e-book, journal, and article type")
            else:
                st.info("No digital records match the selected filters.")
        with right, st.container(border=True):
            st.subheader("Department by resource type")
            matrix_data = digital.groupby(["department_name", "resource_type"], as_index=False).downloads.sum()
            if matrix_data.empty:
                st.info("No digital records match the selected filters.")
            else:
                matrix = matrix_data.pivot(index="department_name", columns="resource_type", values="downloads").fillna(0).astype(int)
                st.dataframe(matrix, width="stretch", alt="Pivot table of digital downloads by department and resource type")
        st.subheader("Most borrowed books and downloaded journals")
        book_rank = resources[resources.resource_type.str.casefold() == "book"].groupby(
            ["title", "book_category"], as_index=False).loans.sum().nlargest(10, "loans").sort_values("loans")
        journal_rank = resources[resources.resource_type.str.casefold() == "journal"].groupby(
            "title", as_index=False).downloads.sum().nlargest(10, "downloads").sort_values("downloads")
        left, right = st.columns(2, gap="large")
        with left, st.container(border=True):
            st.subheader("Top 10 borrowed books")
            if book_rank.empty:
                st.info("No book loans match these filters.")
            else:
                st.echarts_chart({"tooltip": {"trigger": "axis", "valueFormatter": "compact"},
                                  "dataset": {"source": book_rank},
                                  "grid": {"left": 48, "right": 20, "top": 20, "bottom": 48},
                                  "xAxis": {"type": "value", "name": "Loans"}, "yAxis": {"type": "category"},
                                  "series": [{"type": "bar", "encode": {"x": "loans", "y": "title"}}]},
                                 height=390, alt="Ten most borrowed book titles in the selected period")
        with right, st.container(border=True):
            st.subheader("Top 10 downloaded journals")
            if journal_rank.empty:
                st.info("No journal downloads match these filters.")
            else:
                st.echarts_chart({"tooltip": {"trigger": "axis", "valueFormatter": "compact"},
                                  "dataset": {"source": journal_rank},
                                  "grid": {"left": 48, "right": 20, "top": 20, "bottom": 48},
                                  "xAxis": {"type": "value", "name": "Downloads"}, "yAxis": {"type": "category"},
                                  "series": [{"type": "bar", "encode": {"x": "downloads", "y": "title"}}]},
                                 height=390, alt="Ten most downloaded journal titles in the selected period")
        st.subheader("Average loan duration")
        if efficiency.empty:
            st.info("No completed loans with duration data match these filters.")
        else:
            durations = efficiency.groupby(["department_name", "book_category"], as_index=False)[
                ["duration_days_total", "returned_loans"]].sum()
            durations["average_days"] = durations.duration_days_total / durations.returned_loans
            category_duration = efficiency.groupby("book_category", as_index=False)[
                ["duration_days_total", "returned_loans"]].sum()
            category_duration["average_days"] = (
                category_duration.duration_days_total / category_duration.returned_loans
            )
            st.echarts_chart({"tooltip": {"trigger": "axis", "valueFormatter": "%.1f"},
                              "dataset": {"source": category_duration},
                              "xAxis": {"type": "category", "axisLabel": {"rotate": 25}},
                              "yAxis": {"type": "value", "name": "Average days"},
                              "series": [{"type": "bar", "name": "Average days",
                                          "itemStyle": {"borderRadius": [6, 6, 0, 0]},
                                          "encode": {"x": "book_category", "y": "average_days"}}]},
                             height=340, alt="Average completed loan duration in days by book category")
            st.caption("Duration is calculated for completed loans with a recorded return interval, in days.")
            st.dataframe(durations, width="stretch", hide_index=True,
                         alt="Average loan duration by department and book category")
        st.subheader("Undergraduate and graduate usage")
        if student_level.empty:
            st.info("No student-level activity matches these filters.")
        else:
            levels = student_level.groupby("student_group", as_index=False)[["loans", "downloads", "bookings"]].sum()
            st.echarts_chart(grouped_bar(levels, "student_group", ["loans", "downloads", "bookings"]),
                             height=340, alt="Loans, downloads, and room bookings by student level")
            st.dataframe(levels, width="stretch", hide_index=True,
                         alt="Service activity totals for undergraduate and graduate groups")
        dept["total_activity"] = dept[["loans", "downloads", "bookings"]].sum(axis=1)
        st.dataframe(dept.sort_values("total_activity", ascending=False), width="stretch", hide_index=True,
                     alt="Department service totals and ranked activity")

    else:
        st.subheader("When and where are study spaces busiest?")
        if room_data.empty:
            st.info("No room records match the selected date and department filters.")
        else:
            left, right = st.columns([1.3, 1], gap="large")
            with left, st.container(border=True):
                st.subheader("Peak day and time heatmap")
                render_heatmap(room_data)
            with right, st.container(border=True):
                st.subheader("Most used rooms")
                rooms = room_data.groupby(["room_number", "capacity", "has_projector", "has_whiteboard"], as_index=False)[["bookings", "booked_hours"]].sum()
                rooms = rooms.sort_values("bookings", ascending=False)
                st.echarts_chart({"tooltip": {"trigger": "axis", "valueFormatter": "compact"},
                                  "dataset": {"source": rooms},
                                  "grid": {"left": 48, "right": 18, "top": 22, "bottom": 44},
                                  "xAxis": {"type": "category", "axisLabel": {"rotate": 25}},
                                  "yAxis": {"type": "value", "name": "Bookings"},
                                  "series": [{"type": "bar", "encode": {"x": "room_number", "y": "bookings"}}]},
                                 height=360, alt="Room booking ranking for the selected period")
            left, right = st.columns(2, gap="large")
            with left, st.container(border=True):
                st.subheader("Capacity and demand")
                st.echarts_chart({"tooltip": {"trigger": "item"},
                                  "dataset": {"source": rooms},
                                  "xAxis": {"type": "value", "name": "Seats"},
                                  "yAxis": {"type": "value", "name": "Bookings"},
                                  "series": [{"type": "scatter", "symbolSize": 16,
                                              "encode": {"x": "capacity", "y": "bookings",
                                                         "tooltip": ["room_number", "capacity", "bookings", "booked_hours"]}}]},
                                 height=330, alt="Room capacity compared with booking demand")
            with right, st.container(border=True):
                st.subheader("Bookings by purpose")
                purposes = room_data.groupby("purpose", as_index=False)[["bookings", "booked_hours"]].sum().sort_values("bookings", ascending=False)
                st.echarts_chart({"tooltip": {"trigger": "axis", "valueFormatter": "compact"},
                                  "dataset": {"source": purposes},
                                  "xAxis": {"type": "category"}, "yAxis": {"type": "value", "name": "Bookings"},
                                  "series": [{"type": "bar", "encode": {"x": "purpose", "y": "bookings"}}]},
                                 height=330, alt="Room bookings grouped by stated purpose")
            st.subheader("Activity by weekday across services")
            weekday = data.assign(weekday=data.full_date.dt.day_name()).groupby("weekday", as_index=False)[
                ["loans", "downloads", "bookings"]].sum()
            weekday["weekday"] = pd.Categorical(weekday.weekday,
                categories=["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"], ordered=True)
            weekday = weekday.sort_values("weekday")
            st.echarts_chart(grouped_bar(weekday, "weekday", ["loans", "downloads", "bookings"]),
                             height=340, alt="Weekday comparison of loans, digital downloads, and room bookings")
            st.dataframe(rooms, width="stretch", hide_index=True,
                         alt="Room booking counts, booked hours, capacity, and equipment")

    with st.expander("Definitions and data notes"):
        st.markdown("""
        - **Loans** are accepted physical checkout transactions.
        - **Downloads** sum source download counts; one row can represent several downloads.
        - **Bookings** are accepted room reservations; booked hours sum reservation duration.
        - The pie charts show activity counts with unlike units. They do not represent unique people.
        - Source records are synthetic. Digital data has no student identifier, so individual-level cross-service analysis is unavailable.
        """)

except Exception as exc:
    st.error("Could not load the dashboard for this account. Confirm the XAMPP database is running and ask the administrator to check its department access.")

