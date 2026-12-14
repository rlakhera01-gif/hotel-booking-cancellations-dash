# Hotel Booking Cancellations

**DS 650 Data Visualization · Group 6**  
Rajamanaswini Dhannayak, Rahul Lakhera, and Bhargav Peddi

[Open the live dashboard](https://hotel-booking-cancellations-rahul.onrender.com)

This interactive dashboard helps hotel revenue managers see when cancellations occur and which market segments and booking lead times warrant a closer look. It starts with 119,390 bookings across a city hotel and a resort hotel in Portugal. Of those bookings, 44,224 were canceled (37.0%).

## Explore the dashboard

| View | What it shows | How to interact |
|---|---|---|
| Monthly cancellation rate | Cancellation trends by scheduled arrival month and hotel | Click a month to filter the other views. |
| Cancellation rate by market segment | A ranked comparison of cancellation rates across market segments | Click a bar to filter the other views. |
| Booking lead-time heatmap | Cancellation rates for each hotel across four lead-time groups | Click a cell to filter by hotel and lead-time group. |
| Cancellation rate vs. median daily rate | The relationship between median average daily rate (ADR) and cancellation rate across hotel–segment groups | Hover over a point for details. Selecting a market segment highlights its points. |

Use the **Hotel** and **Arrival year** checklists to narrow the dataset. **Clear selections** resets chart selections and keeps the current checklist filters. The summary cards display total bookings, canceled bookings, and the cancellation rate for the current selection.

## Findings from the bundled dataset

- The City Hotel had a **41.7%** cancellation rate, compared with **27.8%** at the Resort Hotel.
- **9.6%** of bookings made 0–7 days ahead were canceled, compared with **50.7%** of bookings made 91 or more days ahead.
- **Groups** had a **61.1%** cancellation rate. Selecting **City Hotel**, **91+ days**, and **Groups** narrows the view to **9,576 bookings**, of which **7,499 (78.3%)** were canceled.
- The default scatterplot shows a Pearson correlation of **`r = 0.33`** across the plotted hotel–segment groups. This is a descriptive association. The app does not estimate how changing room rates would affect cancellations.

These results describe historical bookings at two hotels from 2015 through 2017.

## Data and CSV uploads

The bundled dataset, `data/hotel_bookings.csv.gz`, contains **119,390 rows and 32 columns**. It is a combined copy of the data documented in Antonio, de Almeida, and Nunes, [*Hotel booking demand datasets*](https://doi.org/10.1016/j.dib.2018.11.126), *Data in Brief* 22 (2019), 41–49. The source article is available under CC BY 4.0. The combined CSV is available on [Kaggle](https://www.kaggle.com/datasets/jessemostipak/hotel-booking-demand).

To explore another dataset, upload a CSV with these seven columns:

| Column | Expected content |
|---|---|
| `hotel` | Hotel name or category |
| `is_canceled` | Cancellation flag, `0` or `1` |
| `lead_time` | Days between booking and scheduled arrival |
| `arrival_date_year` | Scheduled arrival year |
| `arrival_date_month` | Full month name, such as `January` |
| `market_segment` | Booking market segment |
| `adr` | Average daily rate |

The app reports missing column names and removes rows with missing or unparseable cancellation flags, lead times, or arrival years, as well as rows with invalid month names. Initial cleaning retains rows with missing ADR. Lead time is grouped into **0–7**, **8–30**, **31–90**, and **91+** days. The bar chart excludes segments with fewer than 20 bookings. The scatterplot applies that minimum to each hotel–segment group.

## How the custom heatmap works

The lead-time heatmap is a custom Dash component. Its React component uses D3 v7 to draw the cells, percentage labels, sequential color legend, and hover tooltips. A cell click sends the selected hotel and lead-time group back to Dash through `setProps`, and the Dash callbacks update the linked charts and summary cards.

## Run locally

From the repository root, create and activate a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell, use `.\.venv\Scripts\Activate.ps1` to activate it. Then install the dependencies and start the app:

```bash
pip install -r requirements.txt
python app.py
```

Open [http://localhost:8050](http://localhost:8050). The bundled dataset loads automatically.

## Deploy

For a Render **Python 3 Web Service**, use the `main` branch and these commands:

| Setting | Value |
|---|---|
| Build command | `pip install -r requirements.txt` |
| Start command | `gunicorn app:server --workers 1 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT` |

Uploaded datasets are held in memory, so this configuration uses one worker. The free Render service may take a moment to start after a period of inactivity.

## Repository contents

| Path | Contents |
|---|---|
| `app.py` | Data preparation, dashboard layout, chart builders, and callbacks |
| `dash_d3_heatmap/` | Custom heatmap component, Python wrapper, and bundled D3 library |
| `assets/` | Dashboard stylesheet |
| `data/hotel_bookings.csv.gz` | Bundled booking dataset |
| `docs/` | Project report and Milestone 1 Tableau workbook |
| `requirements.txt` | Pinned Python dependencies |
| `render.yaml`, `Procfile`, `Dockerfile` | Deployment configuration |
