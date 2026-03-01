# SEC 13F Filing Tracker

A high-performance Streamlit application designed to track, analyze, and aggregate SEC 13F-HR filings from top-tier institutional investment managers.

## Features

- **Fund Search**: Look up specific funds by CIK or Name and view their latest 13F-HR filings.
- **Top Institutions Dashboard**: Aggregate holdings across 33 elite funds to identify the most popular stocks among "smart money".
- **Cluster Buying Dashboard**: Detect 'Cluster Buying' and 'Cluster Selling' signals where multiple high-conviction funds enter or exit the same stock in the same quarter.
- **Individual Fund Driller**: Deep dive into the recent activity of a specific fund, complete with portfolio summaries and a quarterly activity feed.

## Performance

The application leverages Python's `concurrent.futures` to multi-thread SEC EDGAR API index queries, drastically reducing load times. 
It also implements a local disk-based CSV cache (`13f_cache/`) tied to unique SEC Accession Numbers, ensuring lightning-fast subsequent analyses by bypassing slow XML/SGML parsing.

## Installation

1. Clone the repository:
   ```bash
   git clone git@github.com:noivuduc/institution-tracker.git
   cd institution-tracker
   ```

2. Install the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```
   *(Note: Ensure you have `streamlit`, `pandas`, `edgartools`, and `sec-cik-mapper` installed.)*

## Usage

Run the Streamlit application:

```bash
streamlit run app.py
```

## Configuration

In `app.py`, ensure the SEC identity is set to a realistic email address format to avoid being blocked by the SEC EDGAR system:

```python
from edgar import set_identity
set_identity("Institution Tracker institution.tracker@example.com")
```
