# Flight Price Agent — SerpApi Version

This version does **not** use Amadeus. It uses SerpApi's `google_flights` engine to retrieve structured Google Flights results.

## What it does

- Searches IAD to MNL round-trip fares for 2 adults and 1 child/toddler
- Supports editable date fields in a Streamlit UI
- Tracks Economy, Premium Economy, Business, or First
- Saves results to CSV
- Exports results to Google Sheets
- Sends Gmail notifications
- Has Start/Stop buttons for daily searches
- Includes an accessibility checklist for a quadriplegic wheelchair passenger

## 1. Open in PyCharm

1. Unzip the folder.
2. Open PyCharm.
3. Select **Open** and choose this project folder.

## 2. Create a virtual environment

In PyCharm: **File > Settings > Project > Python Interpreter > Add Interpreter > Virtualenv**.

## 3. Install requirements

```bash
pip install -r requirements.txt
```

## 4. Configure `.env`

Copy `.env.example` to `.env` and fill in:

```bash
SERPAPI_KEY=your_serpapi_key_here
EMAIL_USER=your_email@gmail.com
EMAIL_APP_PASSWORD=your_google_app_password
EMAIL_TO=your_email@gmail.com
GOOGLE_SHEET_NAME=Flight Price Tracker
GOOGLE_SERVICE_ACCOUNT_FILE=credentials.json
```

## 5. Google Sheets setup

1. Create a Google Cloud project.
2. Enable Google Sheets API and Google Drive API.
3. Create a service account.
4. Download the JSON key and save it as `credentials.json` in this project folder.
5. Create a Google Sheet named `Flight Price Tracker`.
6. Share that Sheet with the service account email address.

## 6. Run the web app

```bash
python -m streamlit run app.py
```

## 7. Run scheduled daily searches

Open a second PyCharm terminal and run:

```bash
python daily_worker.py
```

Then go to the app and click **Start daily search**.

The daily worker only searches when the Start button has been enabled. Click Stop to pause searches.

## Notes

- SerpApi is not an official Google Flights API from Google; it returns scraped/structured Google Flights data via SerpApi.
- For international accessibility travel, verify wheelchair assistance directly with the airline before purchasing.
- Toddlers in this app are treated as children occupying a seat. If you need lap-infant logic, add the passenger under `infants_in_seat` or adjust the API parameters.
