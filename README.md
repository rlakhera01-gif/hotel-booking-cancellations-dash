# Hotel Booking Cancellations: A Dash App for Hotel Revenue Managers

DS 650 Data Visualization, Group 6: Rajamanaswini Dhannayak, Rahul Lakhera, Bhargav Peddi.

The [original Group 6 deployment](https://hotel-booking-cancellations-czau.onrender.com) is hosted on Render.
This repository carries forward the team's [original project](https://github.com/bhargavpeddi/hotel-booking-cancellations-dash).

More than one in three hotel bookings in our data is canceled (37.0% of 119,390). This Dash app helps a
hotel revenue manager see **when**, **in which market segments**, and **for which lead-time groups**
cancellations happen, so they can identify bookings that warrant closer review.

## What the app does

| Chart | Idiom | Question it answers | Interaction |
|---|---|---|---|
| Monthly cancellation rate by hotel | Line chart (Plotly) | When do cancellations peak, and do the hotels behave alike? | Hover; click a month to filter the other charts |
| Cancellation rate by market segment | Sorted bar chart (Plotly) | Which market segments have the highest cancellation rates? | Hover; click a bar to filter |
| Cancellation rate by lead time and hotel | **Custom D3 heatmap** (`dash_d3_heatmap`) | Are bookings made far in advance riskier? | Hover tooltip; click a cell to filter |
| Cancellation rate vs. median daily rate | Scatterplot (Plotly) | How do median daily rate and cancellation rate vary across hotel–segment groups? | Hover; highlights the selected segment |

Controls: **file upload** (any CSV in the same format), **hotel** checklist, **arrival year** checklist and a
**Clear selections** button. Chart titles update with the plotted data. The scatterplot reports Pearson's
correlation across the plotted hotel–segment groups when it is defined.

### The custom chart
`dash_d3_heatmap/` is a hand-written Dash component. `d3_heatmap.js` is a React function component that
draws the heatmap with D3 v7 (sequential color scale, value labels, legend, tooltip) and sends the clicked
cell back to Dash with `setProps({selected})`. `__init__.py` defines the Python class and tells Dash to serve
the JavaScript (`_js_dist`).

## Data

`data/hotel_bookings.csv.gz` (gzip-compressed CSV): N. Antonio, A. de Almeida and L. Nunes, "Hotel booking demand datasets,"
*Data in Brief* 22 (2019) 41–49, doi:10.1016/j.dib.2018.11.126, CC BY 4.0
([Kaggle copy](https://www.kaggle.com/datasets/jessemostipak/hotel-booking-demand)).
119,390 bookings, 32 columns, arrivals July 2015 to August 2017.

An uploaded CSV must contain these columns: `hotel`, `is_canceled`, `lead_time`, `arrival_date_year`,
`arrival_date_month`, `market_segment`, `adr`. Initial cleaning drops rows with missing or unparseable
cancellation flags, lead times, or arrival years, and rows with invalid month names. Missing ADR is
retained during initial cleaning. Lead time is binned into 0–7, 8–30, 31–90 and 91+ days.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py                      # open http://localhost:8050
```

## Deploy

- **Render** (free web service): connect this repository; `render.yaml` sets the build command
  (`pip install -r requirements.txt`) and start command (`gunicorn app:server ...`).
- **Hugging Face Spaces**: create a Docker Space and upload this repository; the `Dockerfile` serves on port 7860.

The app keeps uploaded datasets in memory, so it runs with one worker (`--workers 1 --threads 4`).
Free hosting tiers sleep when idle, so the first load can take up to a minute.

## Files

```
app.py                     Dash app: data prep, layout, callbacks
dash_d3_heatmap/           custom D3 heatmap component (JS + Python wrapper)
assets/style.css           page styles
data/hotel_bookings.csv.gz default dataset (gzip CSV)
requirements.txt, Procfile, render.yaml, Dockerfile
```
