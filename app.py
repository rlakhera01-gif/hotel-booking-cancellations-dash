"""Hotel Booking Cancellations: a Dash app for hotel revenue managers.

Four linked charts built from an uploaded hotel bookings CSV (the Antonio et al.
"Hotel booking demand" format). The app starts with the bundled dataset; any
CSV with the required columns can be uploaded to replace it.

Charts
  1. Monthly cancellation rate by hotel (line)        - click a month to filter
  2. Cancellation rate by market segment (bar)         - click a bar to filter
  3. Cancellation rate by lead time x hotel (custom D3 heatmap) - click a cell
  4. Cancellation rate vs. median daily rate (scatter) - one point per hotel x segment
Controls: file upload, hotel checklist, arrival-year checklist, clear-selections button.
"""
import base64
import io
import os
import uuid

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import Dash, Input, Output, State, callback_context, dcc, html, no_update

from dash_d3_heatmap import D3Heatmap

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CSV = os.path.join(HERE, "data", "hotel_bookings.csv.gz")

REQUIRED = ["hotel", "is_canceled", "lead_time", "arrival_date_year",
            "arrival_date_month", "market_segment", "adr"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
LEAD_GROUPS = ["0–7 days", "8–30 days", "31–90 days", "91+ days"]
HOTEL_COLORS = {"City Hotel": "#4e79a7", "Resort Hotel": "#f28e2b"}
FALLBACK_COLORS = ["#4e79a7", "#f28e2b", "#59a14f", "#e15759", "#76b7b2", "#edc948"]
GREY = "#b8bcc2"
ACCENT = "#2b5d9b"
MIN_SEGMENT_BOOKINGS = 20  # segments smaller than this are left out of bar/scatter

# ---------------------------------------------------------------------------
# Data loading and preparation
# ---------------------------------------------------------------------------
DATASETS = {}  # dataset id -> prepared DataFrame (kept in memory, newest 5)


def prepare(df):
    """Validate the columns and derive the fields the charts need."""
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError("Missing required column(s): " + ", ".join(missing))
    df = df[REQUIRED].copy()
    df["hotel"] = df["hotel"].astype(str).str.strip()
    df["market_segment"] = df["market_segment"].astype(str).str.strip()
    df["arrival_date_month"] = df["arrival_date_month"].astype(str).str.strip().str.capitalize()
    for col in ["is_canceled", "lead_time", "arrival_date_year", "adr"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["is_canceled", "lead_time", "arrival_date_year"])
    df = df[df["arrival_date_month"].isin(MONTHS)]
    df["is_canceled"] = (df["is_canceled"] > 0).astype(int)
    df["arrival_date_year"] = df["arrival_date_year"].astype(int)
    df["month"] = pd.to_datetime(
        "1 " + df["arrival_date_month"] + " " + df["arrival_date_year"].astype(str),
        format="%d %B %Y")
    df["lead_group"] = pd.cut(df["lead_time"], bins=[-1, 7, 30, 90, np.inf],
                              labels=LEAD_GROUPS).astype(str)
    if df.empty:
        raise ValueError("No usable rows after cleaning.")
    return df.reset_index(drop=True)


def store_dataset(df):
    key = str(uuid.uuid4())
    DATASETS[key] = df
    while len(DATASETS) > 5:
        oldest = next(k for k in DATASETS if k != "default")
        DATASETS.pop(oldest)
    return key


DATASETS["default"] = prepare(pd.read_csv(DEFAULT_CSV))


def hotel_color(hotel, hotels):
    if hotel in HOTEL_COLORS:
        return HOTEL_COLORS[hotel]
    return FALLBACK_COLORS[sorted(hotels).index(hotel) % len(FALLBACK_COLORS)]


def pct(x):
    return f"{x * 100:.1f}%"


# ---------------------------------------------------------------------------
# Filtering helpers (cross-filtering between charts)
# ---------------------------------------------------------------------------
def base_filter(df, hotels, years):
    if hotels is not None:
        df = df[df["hotel"].isin(hotels)]
    if years is not None:
        df = df[df["arrival_date_year"].isin(years)]
    return df


def apply_selections(df, month=None, segment=None, cell=None):
    if month:
        df = df[df["month"] == pd.Timestamp(month)]
    if segment:
        df = df[df["market_segment"] == segment]
    if cell:
        df = df[(df["hotel"] == cell["row"]) & (df["lead_group"] == cell["col"])]
    return df


def selection_month(click):
    try:
        return pd.Timestamp(click["points"][0]["x"]).strftime("%Y-%m-01")
    except (TypeError, KeyError, IndexError, ValueError):
        return None


def selection_segment(click):
    try:
        return click["points"][0]["y"]
    except (TypeError, KeyError, IndexError):
        return None


def empty_figure(message):
    fig = go.Figure()
    fig.add_annotation(text=message, showarrow=False, font=dict(size=14, color="#666"))
    fig.update_layout(xaxis=dict(visible=False), yaxis=dict(visible=False),
                      plot_bgcolor="white", paper_bgcolor="white", height=330,
                      margin=dict(l=20, r=20, t=20, b=20))
    return fig


def style(fig, height=330):
    fig.update_layout(plot_bgcolor="white", paper_bgcolor="white", height=height,
                      margin=dict(l=60, r=20, t=10, b=50),
                      font=dict(family="Inter, Segoe UI, Arial, sans-serif", size=12, color="#333"),
                      hoverlabel=dict(bgcolor="white", font_size=12))
    fig.update_xaxes(showgrid=False, linecolor="#ccc")
    fig.update_yaxes(gridcolor="#eee", zeroline=True, zerolinecolor="#ccc")
    return fig


# ---------------------------------------------------------------------------
# Chart builders. Each returns (title_takeaway, figure or component props)
# ---------------------------------------------------------------------------
def line_chart(df, sel_month):
    if df.empty:
        return "No bookings match the current filters", empty_figure("No data")
    g = (df.groupby(["month", "hotel"])["is_canceled"]
         .agg(rate="mean", n="size", canceled="sum").reset_index())
    hotels = sorted(g["hotel"].unique())
    fig = go.Figure()
    for h in hotels:
        s = g[g["hotel"] == h]
        fig.add_trace(go.Scatter(
            x=s["month"], y=s["rate"], mode="lines+markers", name=h,
            line=dict(color=hotel_color(h, hotels), width=2.5), marker=dict(size=5),
            customdata=np.stack([s["n"], s["canceled"]], axis=-1),
            hovertemplate="<b>%{fullData.name}</b><br>%{x|%B %Y}<br>Cancellation rate: %{y:.1%}"
                          "<br>%{customdata[1]:,} of %{customdata[0]:,} bookings canceled"
                          "<br><i>Click to filter the other charts</i><extra></extra>"))
    if sel_month:
        fig.add_vline(x=pd.Timestamp(sel_month), line=dict(color="#111", width=1.5, dash="dot"))
    style(fig)
    fig.update_yaxes(tickformat=".0%", rangemode="tozero", title="Cancellation rate")
    fig.update_xaxes(title="Scheduled arrival month")
    fig.update_layout(legend=dict(orientation="h", y=1.08, x=0), clickmode="event")

    # Takeaway title
    if len(hotels) >= 2:
        wide = g.pivot(index="month", columns="hotel", values="rate").dropna()
        means = df.groupby("hotel")["is_canceled"].mean().sort_values(ascending=False)
        top, second = means.index[0], means.index[1]
        higher = int((wide[top] > wide[second]).sum()) if len(wide) else 0
        title = (f"{top} cancels more than {second} in {higher} of {len(wide)} months "
                 f"({pct(means.iloc[0])} vs. {pct(means.iloc[1])})")
    else:
        s = g[g["hotel"] == hotels[0]].sort_values("rate", ascending=False).iloc[0]
        title = f"{hotels[0]}: cancellations peak at {pct(s['rate'])} in {s['month']:%B %Y}"
    return title, fig


def bar_chart(df, sel_segment):
    g = (df.groupby("market_segment")["is_canceled"]
         .agg(rate="mean", n="size", canceled="sum").reset_index())
    g = g[g["n"] >= MIN_SEGMENT_BOOKINGS].sort_values("rate")
    if g.empty:
        return "No bookings match the current filters", empty_figure("No data")
    colors = [ACCENT if (sel_segment is None or s == sel_segment) else GREY for s in g["market_segment"]]
    fig = go.Figure(go.Bar(
        x=g["rate"], y=g["market_segment"], orientation="h", marker_color=colors,
        text=[pct(r) for r in g["rate"]], textposition="outside", cliponaxis=False,
        customdata=np.stack([g["n"], g["canceled"]], axis=-1),
        hovertemplate="<b>%{y}</b><br>Cancellation rate: %{x:.1%}"
                      "<br>%{customdata[1]:,} of %{customdata[0]:,} bookings canceled"
                      "<br><i>Click to filter the other charts</i><extra></extra>"))
    style(fig)
    fig.update_xaxes(tickformat=".0%", range=[0, max(0.1, g["rate"].max() * 1.18)],
                     title="Cancellation rate", gridcolor="#eee", showgrid=True)
    fig.update_yaxes(title=None, gridcolor="rgba(0,0,0,0)")
    fig.update_layout(margin=dict(l=110, r=30, t=10, b=50), clickmode="event")
    top = g.iloc[-1]
    low = g.iloc[0]
    title = (f"The {top['market_segment']} segment cancels most ({pct(top['rate'])}); "
             f"{low['market_segment']} cancels least ({pct(low['rate'])})")
    return title, fig


def heatmap_data(df):
    g = (df.groupby(["hotel", "lead_group"])["is_canceled"]
         .agg(value="mean", n="size", canceled="sum").reset_index())
    rows = sorted(g["hotel"].unique())
    cols = [c for c in LEAD_GROUPS if c in set(g["lead_group"])]
    data = [{"row": r.hotel, "col": r.lead_group, "value": float(r.value),
             "n": int(r.n), "canceled": int(r.canceled)} for r in g.itertuples()]
    if not data:
        return "No bookings match the current filters", [], [], [], 0.6
    overall = df.groupby("lead_group")["is_canceled"].mean()
    if "0–7 days" in overall and "91+ days" in overall:
        title = (f"Cancellation rates by lead time: "
                 f"{pct(overall['0–7 days'])} (0–7 days) vs. {pct(overall['91+ days'])} (91+ days)")
    elif len(overall) == 1:
        group = overall.index[0]
        title = f"Cancellation rate for {group} lead time: {pct(overall.iloc[0])}"
    else:
        top = overall.idxmax()
        title = f"Highest cancellation rate among visible lead-time groups: {top} ({pct(overall.max())})"
    max_value = max(0.6, float(g["value"].max()))
    return title, data, rows, cols, round(max_value, 2)


def scatter_chart(df, sel_segment):
    g = (df.groupby(["hotel", "market_segment"])
         .agg(rate=("is_canceled", "mean"), adr=("adr", "median"),
              lead=("lead_time", "median"), n=("is_canceled", "size")).reset_index())
    g = g[g["n"] >= MIN_SEGMENT_BOOKINGS]
    if g.empty:
        return "No bookings match the current filters", empty_figure("No data")
    hotels = sorted(g["hotel"].unique())
    fig = go.Figure()
    for h in hotels:
        s = g[g["hotel"] == h]
        sizes = [16 if (sel_segment and seg == sel_segment) else 11 for seg in s["market_segment"]]
        opac = [1.0 if (sel_segment is None or seg == sel_segment) else 0.35 for seg in s["market_segment"]]
        fig.add_trace(go.Scatter(
            x=s["adr"], y=s["rate"], mode="markers", name=h,
            marker=dict(color=hotel_color(h, hotels), size=sizes, opacity=opac,
                        line=dict(color="white", width=1)),
            customdata=np.stack([s["market_segment"], s["n"], s["lead"]], axis=-1),
            hovertemplate="<b>%{fullData.name}, %{customdata[0]}</b><br>Median daily rate: %{x:.0f}"
                          "<br>Cancellation rate: %{y:.1%}<br>Bookings: %{customdata[1]:,}"
                          "<br>Median lead time: %{customdata[2]:.0f} days<extra></extra>"))
    style(fig)
    fig.update_yaxes(tickformat=".0%", rangemode="tozero", title="Cancellation rate")
    fig.update_xaxes(title="Median average daily rate (ADR, EUR)", rangemode="tozero",
                     showgrid=True, gridcolor="#eee")
    fig.update_layout(legend=dict(orientation="h", y=1.08, x=0))
    r = g["adr"].corr(g["rate"]) if len(g) >= 3 else np.nan
    title = "Median daily rate vs. cancellation rate across hotel–segment groups"
    if np.isfinite(r):
        title += f" (r = {r:.2f})"
    return title, fig


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------
app = Dash(__name__, title="Hotel Booking Cancellations")
server = app.server  # for gunicorn


def card(title_id, chart, note):
    return html.Div(className="card", children=[
        html.H3(id=title_id, className="card-title"),
        chart,
        html.P(note, className="card-note"),
    ])


def control_options(df):
    hotels = sorted(df["hotel"].unique())
    years = sorted(df["arrival_date_year"].unique())
    return ([{"label": h, "value": h} for h in hotels], hotels,
            [{"label": str(y), "value": int(y)} for y in years], [int(y) for y in years])


h_opts, h_vals, y_opts, y_vals = control_options(DATASETS["default"])

app.layout = html.Div(className="page", children=[
    dcc.Store(id="dataset-id", data="default"),
    html.Header(className="header", children=[
        html.H1("Hotel Booking Cancellations"),
        html.P("Where, when and for which bookings do cancellations happen? A dashboard for hotel "
               "revenue managers. Click a month, a segment bar or a heatmap cell to filter the other charts."),
    ]),
    html.Div(className="controls", children=[
        dcc.Upload(id="upload", className="upload", multiple=False, accept=".csv",
                   children=html.Div(["Drop a bookings CSV here or ", html.A("choose a file")])),
        html.Div(className="control", children=[
            html.Label("Hotel"),
            dcc.Checklist(id="hotel-filter", options=h_opts, value=h_vals, inline=True),
        ]),
        html.Div(className="control", children=[
            html.Label("Arrival year"),
            dcc.Checklist(id="year-filter", options=y_opts, value=y_vals, inline=True),
        ]),
        html.Button("Clear selections", id="clear", n_clicks=0, className="clear-btn"),
    ]),
    html.Div(id="status", className="status"),
    html.Div(id="kpis", className="kpis"),
    html.Div(className="grid", children=[
        card("line-title", dcc.Graph(id="line", config={"displayModeBar": False}),
             "Line chart. Position: arrival month (x) and cancellation rate (y); hue: hotel. "
             "Click a point to filter the other charts to that month."),
        card("bar-title", dcc.Graph(id="bar", config={"displayModeBar": False}),
             f"Bar chart, sorted by rate. Length: cancellation rate. Segments with fewer than "
             f"{MIN_SEGMENT_BOOKINGS} bookings are hidden. Click a bar to filter."),
        card("heat-title", D3Heatmap(id="heat", data=[], rows=[], cols=[], selected=None,
                                     ariaLabel="Cancellation rate by hotel and booking lead time"),
             "Custom D3 heatmap. Rows: hotel; columns: ordered lead-time groups; "
             "color: cancellation rate (sequential). Click a cell to filter."),
        card("scatter-title", dcc.Graph(id="scatter", config={"displayModeBar": False}),
             "Scatterplot, one point per hotel and market segment. Position: median daily "
             "rate (x) and cancellation rate (y); hue: hotel. The selected segment is enlarged."),
    ]),
    html.Footer(className="footer", children=[
        "Data: N. Antonio, A. de Almeida, L. Nunes, “Hotel booking demand datasets,” Data in Brief 22 "
        "(2019), CC BY 4.0. DS 650 Group 6: Rajamanaswini Dhannayak, Rahul Lakhera, Bhargav Peddi.",
    ]),
])


# ---------------------------------------------------------------------------
# Callbacks
# ---------------------------------------------------------------------------
@app.callback(
    Output("dataset-id", "data"),
    Output("status", "children"),
    Output("hotel-filter", "options"), Output("hotel-filter", "value"),
    Output("year-filter", "options"), Output("year-filter", "value"),
    Input("upload", "contents"),
    State("upload", "filename"),
    prevent_initial_call=True,
)
def load_upload(contents, filename):
    """Parse an uploaded CSV, validate it, and reset the controls to its values."""
    if contents is None:
        return (no_update,) * 6
    try:
        _, b64 = contents.split(",", 1)
        raw = base64.b64decode(b64)
        df = prepare(pd.read_csv(io.BytesIO(raw)))
    except Exception as exc:  # show the problem instead of crashing
        return (no_update, html.Span(f"Could not use {filename}: {exc}", className="error"),
                no_update, no_update, no_update, no_update)
    key = store_dataset(df)
    ho, hv, yo, yv = control_options(df)
    msg = f"Loaded {filename}: {len(df):,} bookings, {df['is_canceled'].mean() * 100:.1f}% canceled."
    return key, msg, ho, hv, yo, yv


@app.callback(
    Output("line", "clickData"), Output("bar", "clickData"), Output("heat", "selected"),
    Input("clear", "n_clicks"), Input("dataset-id", "data"),
    prevent_initial_call=True,
)
def clear_selections(_, __):
    return None, None, None


@app.callback(
    Output("kpis", "children"),
    Output("line-title", "children"), Output("line", "figure"),
    Output("bar-title", "children"), Output("bar", "figure"),
    Output("heat-title", "children"), Output("heat", "data"), Output("heat", "rows"),
    Output("heat", "cols"), Output("heat", "maxValue"),
    Output("scatter-title", "children"), Output("scatter", "figure"),
    Input("dataset-id", "data"),
    Input("hotel-filter", "value"), Input("year-filter", "value"),
    Input("line", "clickData"), Input("bar", "clickData"), Input("heat", "selected"),
)
def update_charts(dataset_id, hotels, years, line_click, bar_click, cell):
    df = DATASETS.get(dataset_id, DATASETS["default"])
    df = base_filter(df, hotels, years)
    month = selection_month(line_click)
    segment = selection_segment(bar_click)
    if cell and (cell.get("row") not in set(df["hotel"])):
        cell = None

    # Each chart is filtered by the selections made in the OTHER charts.
    line_t, line_f = line_chart(apply_selections(df, segment=segment, cell=cell), month)
    bar_t, bar_f = bar_chart(apply_selections(df, month=month, cell=cell), segment)
    heat_t, heat_d, heat_r, heat_c, heat_m = heatmap_data(apply_selections(df, month=month, segment=segment))
    sc_t, sc_f = scatter_chart(apply_selections(df, month=month, cell=cell), segment)

    sel = apply_selections(df, month=month, segment=segment, cell=cell)
    parts = []
    if month:
        parts.append(pd.Timestamp(month).strftime("%B %Y"))
    if segment:
        parts.append(segment)
    if cell:
        parts.append(f"{cell['row']}, {cell['col']} ahead")
    scope = "Selection: " + " · ".join(parts) if parts else "All bookings in the filters"
    kpis = [
        html.Div(className="kpi", children=[html.Span(f"{len(sel):,}", className="kpi-value"),
                                           html.Span("bookings", className="kpi-label")]),
        html.Div(className="kpi", children=[html.Span(f"{int(sel['is_canceled'].sum()):,}", className="kpi-value"),
                                           html.Span("canceled", className="kpi-label")]),
        html.Div(className="kpi", children=[html.Span(pct(sel["is_canceled"].mean()) if len(sel) else "–",
                                                     className="kpi-value"),
                                           html.Span("cancellation rate", className="kpi-label")]),
        html.Div(className="kpi scope", children=scope),
    ]
    return (kpis, line_t, line_f, bar_t, bar_f, heat_t, heat_d, heat_r, heat_c, heat_m, sc_t, sc_f)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8050))
    app.run(host="0.0.0.0", port=port, debug=False)
