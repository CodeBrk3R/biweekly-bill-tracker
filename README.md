# Biweekly Bill Tracker — Per-User Version

Same tracker, but each visitor gets their own bills.

## How it works
- Bills are saved in each visitor's own browser localStorage (their cache), key `bill_tracker_data` — about 5-10 MB, persists across refreshes.
- Nothing is written to a shared file on the server, so visitors never see or overwrite each other's bills.
- A new visitor starts blank (no bills). Your old bills are NOT seeded for them.
- Sidebar has Export my bills (JSON) and Import my bills (JSON) so you can back up, or move to another browser/device.
- Clearing browser data erases that browser's bills — export a backup first.

## For Michael: moving your bills in
Your current bills live in `bill_tracker_data.json` in the original folder.
In this version, open the sidebar, use Import my bills, and pick that JSON file.
It will load only into your browser.

## Run it
```
pip install -r requirements.txt
streamlit run bill_tracker_app.py
```

## Files
- `bill_tracker_app.py` — Streamlit UI (run this)
- `bill_tracker_model.py` — data model, plus `to_dict` / `from_dict` / `empty_data` for browser storage
- `requirements.txt` — streamlit + streamlit-extras (for localStorage)
- `test_model.py` — sanity tests for the model (`python3 test_model.py`)
