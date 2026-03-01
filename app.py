import streamlit as st
import pandas as pd
import os
import concurrent.futures
from edgar import set_identity, Company
from sec_cik_mapper import StockMapper

CACHE_DIR = "13f_cache"
os.makedirs(CACHE_DIR, exist_ok=True)

# Setup SEC Identity
st.set_page_config(page_title="SEC 13F Filing Tracker", page_icon="📈")
set_identity("Institution Tracker institution.tracker@example.com") # Must be a realistic format to avoid SEC blocks

st.title("SEC 13F Filing Tracker")
st.write("Track the most recent 13F-HR filings for institutional investment managers.")

# The master list of top institutional investors
MASTER_INSTITUTIONS = {
    # The Legends
    "Berkshire Hathaway Inc": "0001067983",
    "Scion Asset Management, LLC": "0001649339",
    "Pershing Square Capital Management, L.P.": "0001336528",
    "Duquesne Family Office LLC": "0001521304",
    "Appaloosa LP": "0001006438",
    "Baupost Group LLC/MA": "0001061768",
    "Daily Journal Corp": "0000783412",
    "Icahn Carl C": "0000921669",
    "Greenlight Capital Inc": "0001079114",
    "Oaktree Capital Management LP": "0001403528",
    # Growth and Tech
    "Tiger Global Management LLC": "0001167483",
    "Viking Global Investors LP": "0001103804",
    "Coatue Management LLC": "0001167557",
    "Altimeter Capital Management, LP": "0001513845",
    "ARK Investment Management LLC": "0001605941",
    "Lone Pine Capital LLC": "0001061240",
    "TCI Fund Management Ltd": "0001331122",
    "Third Point LLC": "0001040273",
    # Quant and Multi-Strategy
    "Renaissance Technologies LLC": "0001037389",
    "Citadel Advisors LLC": "0001423053",
    "Bridgewater Associates, LP": "0001350694",
    "Two Sigma Investments, LP": "0001179342",
    "Millennium Management LLC": "0001270973",
    "Point72 Asset Management, L.P.": "0001603466",
    "D. E. Shaw & Co., Inc.": "0001009207",
    "AQR Capital Management LLC": "0001167556",
    # Institutional Giants
    "BlackRock Inc.": "0002012383", # Using the parent BlackRock Inc CIK
    "Vanguard Group Inc": "0000102909",
    "FMR LLC": "0000315066",
    "State Street Corp": "0000093751",
    "JPMorgan Chase & Co": "0000019617",
    "Bill & Melinda Gates Foundation Trust": "0001166559",
    "Temasek Holdings (Private) Ltd": "0001021944"
}

# Sidebar for Navigation
st.sidebar.header("Navigation")
page_selection = st.sidebar.radio("Go to", [
    "Fund Search", 
    "Top Institutions Dashboard",
    "Cluster Buying Dashboard",
    "Individual Fund Driller"
])

st.sidebar.markdown("---")

# Initialize mapper
@st.cache_resource
def get_mapper():
    return StockMapper()

mapper = get_mapper()
df_mapper = mapper.raw_dataframe

# Helper function to find CIK by Name
def find_ciks_by_name(name_query):
    # Case insensitive search
    matches = df_mapper[df_mapper['Name'].str.contains(name_query, case=False, na=False)]
    return matches

if page_selection == "Fund Search":
    st.sidebar.header("Search")
    search_input = st.sidebar.text_input("Enter a 10-digit CIK or Fund Name (e.g., 'Berkshire Hathaway')")
    
    if search_input:
        cik_to_search = None
        target_name = None

        if search_input.isdigit():
            # Input is a CIK (or looks like one)
            cik_to_search = search_input.zfill(10)
            
            # Try to find the name from our mapper for better display
            matches = df_mapper[df_mapper['CIK'] == cik_to_search]
            if not matches.empty:
                target_name = matches.iloc[0]['Name']
        else:
            # Input is likely a name
            matches = find_ciks_by_name(search_input)
            
            if matches.empty:
                st.error(f"Could not find a matching CIK for the name: '{search_input}'. Please try a different name or use the exact CIK.")
            elif len(matches) > 1:
                st.warning(f"Found {len(matches)} matches for '{search_input}'. Showing results for the first match.")
                st.dataframe(matches[['CIK', 'Name', 'Ticker']].head())
                cik_to_search = matches.iloc[0]['CIK']
                target_name = matches.iloc[0]['Name']
            else:
                cik_to_search = matches.iloc[0]['CIK']
                target_name = matches.iloc[0]['Name']

        if cik_to_search:
            st.subheader("Data source: SEC EDGAR")
            
            display_name = target_name if target_name else f"Entity with CIK {cik_to_search}"
            st.write(f"Querying filings for: **{display_name}** (CIK: `{cik_to_search}`)")

            def format_currency(val):
                if pd.isna(val):
                    return "$0"
                # Value is usually in thousands or exact, edgartools holdings value is typically exact in $
                # Let's format it to $M or $B
                if val >= 1_000_000_000:
                    return f"${val / 1_000_000_000:.2f}B"
                elif val >= 1_000_000:
                    return f"${val / 1_000_000:.2f}M"
                elif val >= 1_000:
                    return f"${val / 1_000:.2f}K"
                else:
                    return f"${val:.2f}"

            with st.spinner("Fetching 13F-HR filings..."):
                try:
                    company = Company(cik_to_search)
                    # Form 13F is filed by institutional investment managers
                    filings = company.get_filings(form="13F-HR")
                    
                    if filings and len(filings) > 0:
                        latest_filing = filings[0]
                        
                        st.success("Successfully retrieved filing data.")
                        
                        col1, col2 = st.columns(2)
                        with col1:
                            st.metric("Official SEC Name", latest_filing.company)
                        with col2:
                            st.metric("Latest 13F-HR Date", str(latest_filing.filing_date))
                        
                        st.write(f"**Accession No:** `{latest_filing.accession_no}`")
                        st.markdown(f"[View Document on SEC EDGAR]({latest_filing.homepage_url})")

                        st.markdown("---")
                        st.subheader("Holdings Analysis")
                        
                        # Try to get previous filing for comparison
                        has_comparison = False
                        if len(filings) >= 2:
                            previous_filing = filings[1]
                            try:
                                latest_obj = latest_filing.obj()
                                prev_obj = previous_filing.obj()
                                comparison = latest_obj.compare_holdings(prev_obj)
                                comp_df = comparison.data
                                has_comparison = True
                                st.info(f"Comparing latest filing ({latest_filing.filing_date}) with previous filing ({previous_filing.filing_date})")
                            except Exception as e:
                                st.warning(f"Could not generate quarterly comparison: {e}")
                                latest_obj = latest_filing.obj()
                        else:
                            st.info("Only one filing found. Quarterly comparison is not available.")
                            latest_obj = latest_filing.obj()

                        # Setup Tabs
                        tab1, tab2, tab3 = st.tabs(['New Positions', 'Increased/Decreased', 'Full Portfolio'])

                        with tab1:
                            if has_comparison and not comp_df.empty:
                                new_pos = comp_df[comp_df['Status'] == 'NEW'].copy()
                                if not new_pos.empty:
                                    new_pos['Formatted Value'] = new_pos['Value'].apply(format_currency)
                                    display_cols = ['Ticker', 'Issuer', 'Shares', 'Formatted Value', 'Status']
                                    # some 13Fs might not have Ticker, so we handle missing keys gracefully
                                    cols_to_show = [c for c in display_cols if c in new_pos.columns]
                                    st.dataframe(new_pos[cols_to_show], use_container_width=True, hide_index=True)
                                else:
                                    st.write("No new positions found in this quarter.")
                            else:
                                st.write("Comparison data not available.")

                        with tab2:
                            if has_comparison and not comp_df.empty:
                                changed_pos = comp_df[comp_df['Status'].isin(['INCREASED', 'DECREASED'])].copy()
                                if not changed_pos.empty:
                                    changed_pos['Formatted Value'] = changed_pos['Value'].apply(format_currency)
                                    # Display share changes
                                    display_cols = ['Ticker', 'Issuer', 'Status', 'Shares', 'PrevShares', 'ShareChange', 'ShareChangePct', 'Formatted Value']
                                    cols_to_show = [c for c in display_cols if c in changed_pos.columns]
                                    st.dataframe(changed_pos[cols_to_show], use_container_width=True, hide_index=True)
                                else:
                                    st.write("No increased or decreased positions found in this quarter.")
                            else:
                                st.write("Comparison data not available.")

                        with tab3:
                            try:
                                holdings_df = latest_obj.holdings
                                if isinstance(holdings_df, pd.DataFrame) and not holdings_df.empty:
                                    full_df = holdings_df.copy()
                                    if 'Value' in full_df.columns:
                                        full_df['Formatted Value'] = full_df['Value'].apply(format_currency)
                                    
                                    display_cols = ['Ticker', 'Issuer', 'Class', 'SharesPrnAmount', 'Formatted Value', 'Type']
                                    cols_to_show = [c for c in display_cols if c in full_df.columns]
                                    st.dataframe(full_df[cols_to_show] if cols_to_show else full_df, use_container_width=True, hide_index=True)
                                else:
                                    st.write("No holdings data could be parsed.")
                            except Exception as e:
                                st.error(f"Could not load full portfolio: {e}")

                    else:
                        st.warning(f"No 13F-HR filings found for this entity (CIK: {cik_to_search}). They may not be an institutional investment manager required to file Form 13F.")

                except Exception as e:
                    st.error(f"An error occurred while fetching data from the SEC EDGAR system.")
                    st.exception(e)

    else:
        st.info("👈 Enter a target CIK or Fund Name in the sidebar to begin.")

elif page_selection == "Top Institutions Dashboard":
    st.header("Top Institutions Dashboard")
    st.write("Aggregated analytics from a curated list of elite investment funds.")

    st.write("**Tracked Elite Funds:**")
    
    # Add a searchable multiselect filter
    selected_funds = st.multiselect(
        "Select funds to include in the aggregation (leave empty to select all):",
        options=list(MASTER_INSTITUTIONS.keys()),
        default=[] # Empty means select all in our logic below
    )
    
    # Determine which funds to actually query
    funds_to_query = {name: MASTER_INSTITUTIONS[name] for name in selected_funds} if selected_funds else MASTER_INSTITUTIONS

    def fetch_single_fund_aggregated(name, cik):
        try:
            company = Company(cik)
            filings = company.get_filings(form="13F-HR")
            if filings and len(filings) > 0:
                latest = filings[0]
                acc_num = latest.accession_no
                cache_path = os.path.join(CACHE_DIR, f"{cik}_{acc_num}.csv")
                
                if os.path.exists(cache_path):
                    holdings_df = pd.read_csv(cache_path)
                else:
                    holdings_df = latest.obj().holdings
                    if isinstance(holdings_df, pd.DataFrame) and not holdings_df.empty:
                        holdings_df.to_csv(cache_path, index=False)
                        
                if isinstance(holdings_df, pd.DataFrame) and not holdings_df.empty:
                    if 'Ticker' in holdings_df.columns:
                        valid_df = holdings_df.dropna(subset=['Ticker']).copy()
                        valid_df['Fund_Name'] = name
                        return valid_df[['Ticker', 'Issuer', 'Fund_Name']]
        except Exception as e:
            pass
        return None

    @st.cache_data(ttl=3600)
    def get_aggregated_holdings_data(funds_dict):
        all_holdings = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            future_to_fund = {executor.submit(fetch_single_fund_aggregated, name, cik): name for name, cik in funds_dict.items()}
            for future in concurrent.futures.as_completed(future_to_fund):
                res = future.result()
                if res is not None:
                    all_holdings.append(res)
        
        if all_holdings:
            master_df = pd.concat(all_holdings, ignore_index=True)
            return master_df
        return pd.DataFrame()

    with st.spinner(f"Aggregating SEC data across {len(funds_to_query)} Elite Funds (this may take a moment)..."):
        master_holdings_df = get_aggregated_holdings_data(funds_to_query)

    if not master_holdings_df.empty:
        # Calculate most frequently appearing tickers
        # Group by Ticker, count unique funds that hold it
        popularity_df = master_holdings_df.groupby(['Ticker', 'Issuer'])['Fund_Name'].nunique().reset_index()
        popularity_df = popularity_df.rename(columns={'Fund_Name': 'Fund Count'})
        popularity_df = popularity_df.sort_values(by='Fund Count', ascending=False)
        
        top_10 = popularity_df.head(10)
        
        if not top_10.empty:
            most_popular_row = top_10.iloc[0]
            st.metric(
                label="Most Popular Stock (Number of Selected Funds Holding)", 
                value=f"{most_popular_row['Ticker']} ({most_popular_row['Issuer']})",
                delta=f"{most_popular_row['Fund Count']} / {len(funds_to_query)} Funds"
            )

            st.subheader("Top 10 Most Owned Stocks")
            # Prepare data for bar chart
            chart_data = top_10.set_index('Ticker')[['Fund Count']]
            st.bar_chart(chart_data)
            
            with st.expander("View Data Table"):
                st.dataframe(top_10, use_container_width=True, hide_index=True)
        else:
            st.warning("Not enough ticker data available to aggregate.")
    else:
        st.error("Could not retrieve or aggregate holdings data for the elite funds.")

elif page_selection == "Cluster Buying Dashboard":
    st.header("Cluster Buying Dashboard")
    st.write("Detect 'Cluster Buying' signals where multiple top-tier hedge funds enter the same stock in the same quarter.")

    st.write("**Tracked High-Conviction Funds:**")
    st.write(f"Analyzing {len(MASTER_INSTITUTIONS)} funds including The Legends, Growth & Tech, Quant, and Institutional Giants.")

    def fetch_single_cluster_funds(name, cik):
        try:
            company = Company(cik)
            filings = company.get_filings(form="13F-HR")
            if filings and len(filings) >= 2:
                latest = filings[0]
                previous = filings[1]
                
                # Fetch latest
                l_acc = latest.accession_no
                l_cache = os.path.join(CACHE_DIR, f"{cik}_{l_acc}.csv")
                if os.path.exists(l_cache):
                    curr_df = pd.read_csv(l_cache)
                else:
                    curr_df = latest.obj().holdings
                    if isinstance(curr_df, pd.DataFrame) and not curr_df.empty:
                        curr_df.to_csv(l_cache, index=False)
                        
                # Fetch previous
                p_acc = previous.accession_no
                p_cache = os.path.join(CACHE_DIR, f"{cik}_{p_acc}.csv")
                if os.path.exists(p_cache):
                    prev_df = pd.read_csv(p_cache)
                else:
                    prev_df = previous.obj().holdings
                    if isinstance(prev_df, pd.DataFrame) and not prev_df.empty:
                        prev_df.to_csv(p_cache, index=False)
                        
                if isinstance(curr_df, pd.DataFrame) and not curr_df.empty and isinstance(prev_df, pd.DataFrame) and not prev_df.empty:
                    if 'Ticker' not in curr_df.columns or 'Ticker' not in prev_df.columns:
                        return None
                        
                    curr_total = curr_df['Value'].sum() if 'Value' in curr_df.columns else 0
                    prev_total = prev_df['Value'].sum() if 'Value' in prev_df.columns else 0
                    
                    curr_tickers = set(curr_df['Ticker'].dropna())
                    prev_tickers = set(prev_df['Ticker'].dropna())
                    
                    new_tickers = curr_tickers - prev_tickers
                    exited_tickers = prev_tickers - curr_tickers
                    
                    new_pos = curr_df[curr_df['Ticker'].isin(new_tickers)].copy()
                    exits_df = prev_df[prev_df['Ticker'].isin(exited_tickers)].copy()
                    
                    filing_date = str(latest.filing_date)
                    
                    # Process New
                    if not new_pos.empty:
                        new_pos['Fund_Name'] = name
                        if curr_total > 0 and 'Value' in new_pos.columns:
                            new_pos['Portfolio %'] = (new_pos['Value'] / curr_total * 100).map("{:.2f}%".format)
                        else:
                            new_pos['Portfolio %'] = "N/A"
                        new_pos['Filing Date'] = filing_date
                        
                        cols_new = ['Ticker', 'Issuer', 'Fund_Name', 'Filing Date', 'Portfolio %']
                        if 'Value' in new_pos.columns: cols_new.append('Value')
                        processed_new = new_pos[[c for c in cols_new if c in new_pos.columns]]
                    else:
                        processed_new = pd.DataFrame()
                        
                    # Process Exits
                    if not exits_df.empty:
                        exits_df['Fund_Name'] = name
                        if prev_total > 0 and 'Value' in exits_df.columns:
                            exits_df['Prev Portfolio %'] = (exits_df['Value'] / prev_total * 100).map("{:.2f}%".format)
                        else:
                            exits_df['Prev Portfolio %'] = "N/A"
                        exits_df['Filing Date'] = filing_date
                        
                        cols_exits = ['Ticker', 'Issuer', 'Fund_Name', 'Filing Date', 'Prev Portfolio %']
                        if 'Value' in exits_df.columns: cols_exits.append('Value')
                        processed_exits = exits_df[[c for c in cols_exits if c in exits_df.columns]]
                    else:
                        processed_exits = pd.DataFrame()
                        
                    return {
                        "new_pos": processed_new,
                        "exits_df": processed_exits,
                        "new_tickers": new_tickers,
                        "exited_tickers": exited_tickers
                    }
        except Exception as e:
            pass
        return None

    @st.cache_data(ttl=86400)
    def get_cluster_buys(funds_dict):
        new_buys_counter = {}
        all_new_buys = []
        exits_counter = {}
        all_exits = []
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            future_to_fund = {executor.submit(fetch_single_cluster_funds, name, cik): name for name, cik in funds_dict.items()}
            for future in concurrent.futures.as_completed(future_to_fund):
                res = future.result()
                if res is not None:
                    # New
                    if not res["new_pos"].empty:
                        all_new_buys.append(res["new_pos"])
                    for t in res["new_tickers"]:
                        new_buys_counter[t] = new_buys_counter.get(t, 0) + 1
                        
                    # Exits
                    if not res["exits_df"].empty:
                        all_exits.append(res["exits_df"])
                    for t in res["exited_tickers"]:
                        exits_counter[t] = exits_counter.get(t, 0) + 1
                        
        return new_buys_counter, all_new_buys, exits_counter, all_exits

    with st.spinner("Analyzing filings to find cluster buys and sells..."):
        new_buys_counter, all_new_buys, exits_counter, all_exits = get_cluster_buys(MASTER_INSTITUTIONS)

    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Top 10 Most Frequently 'Newly Bought' Stocks")
        if new_buys_counter:
            cluster_buys = {ticker: count for ticker, count in new_buys_counter.items() if count >= 2}
            
            if cluster_buys:
                st.success(f"Found {len(cluster_buys)} Cluster Buy Signals!")
                cluster_df = pd.DataFrame(list(cluster_buys.items()), columns=['Ticker', 'Fund Count'])
                cluster_df = cluster_df.sort_values(by='Fund Count', ascending=False)
                
                # Show top 10 on chart
                top_10_buys = cluster_df.head(10)
                chart_data_buys = top_10_buys.set_index('Ticker')[['Fund Count']]
                st.bar_chart(chart_data_buys)
                
                # Show full list
                st.write("**Full List of Cluster Buys (Sorted by Count):**")
                st.dataframe(cluster_df, use_container_width=True, hide_index=True)
                
                # Show details of who bought what for these clusters
                if all_new_buys:
                    master_new_buys_df = pd.concat(all_new_buys, ignore_index=True)
                    cluster_details = master_new_buys_df[master_new_buys_df['Ticker'].isin(cluster_buys.keys())]
                    with st.expander("View Details: Who bought what?"):
                        st.dataframe(cluster_details.sort_values(by='Ticker'), use_container_width=True, hide_index=True)
            else:
                st.info("No Cluster Buys (same stock newly bought by >=2 funds) detected in the most recent quarter.")
        else:
            st.warning("Could not retrieve enough data to compute cluster buys, or no new positions were found.")

    with col2:
        st.subheader("Top 10 Most Frequently 'Sold Out' Stocks")
        if exits_counter:
            cluster_sells = {ticker: count for ticker, count in exits_counter.items() if count >= 2}
            
            if cluster_sells:
                st.success(f"Found {len(cluster_sells)} Cluster Sell Signals!")
                sells_df = pd.DataFrame(list(cluster_sells.items()), columns=['Ticker', 'Fund Count'])
                sells_df = sells_df.sort_values(by='Fund Count', ascending=False)
                
                # Show top 10 on chart
                top_10_sells = sells_df.head(10)
                chart_data_sells = top_10_sells.set_index('Ticker')[['Fund Count']]
                st.bar_chart(chart_data_sells)
                
                # Show full list
                st.write("**Full List of Cluster Exits (Sorted by Count):**")
                st.dataframe(sells_df, use_container_width=True, hide_index=True)
                
                # Show details of who sold what for these clusters
                if all_exits:
                    master_exits_df = pd.concat(all_exits, ignore_index=True)
                    exit_details = master_exits_df[master_exits_df['Ticker'].isin(cluster_sells.keys())]
                    with st.expander("View Details: Who sold what?"):
                        st.dataframe(exit_details.sort_values(by='Ticker'), use_container_width=True, hide_index=True)
            else:
                st.info("No Cluster Sells (same stock fully exited by >=2 funds) detected in the most recent quarter.")
        else:
            st.warning("Could not retrieve enough data to compute cluster sells, or no full exits were found.")

elif page_selection == "Individual Fund Driller":
    st.header("Individual Fund Driller")
    st.write("Deep dive into the recent activity of a specific high-conviction fund.")

    # Fund Selection
    selected_fund_name = st.selectbox("Select a High-Conviction Fund:", list(MASTER_INSTITUTIONS.keys()))
    cik_to_search = MASTER_INSTITUTIONS[selected_fund_name]

    def format_currency(val):
        if pd.isna(val):
            return "$0"
        if val >= 1_000_000_000:
            return f"${val / 1_000_000_000:.2f}B"
        elif val >= 1_000_000:
            return f"${val / 1_000_000:.2f}M"
        elif val >= 1_000:
            return f"${val / 1_000:.2f}K"
        else:
            return f"${val:.2f}"

    with st.spinner(f"Fetching data for {selected_fund_name}..."):
        try:
            company = Company(cik_to_search)
            filings = company.get_filings(form="13F-HR")
            
            if filings and len(filings) > 0:
                latest_filing = filings[0]
                
                # Check cache for latest
                l_acc = latest_filing.accession_no
                l_cache = os.path.join(CACHE_DIR, f"{cik_to_search}_{l_acc}.csv")
                if os.path.exists(l_cache):
                    holdings_df = pd.read_csv(l_cache)
                else:
                    holdings_df = latest_filing.obj().holdings
                    if isinstance(holdings_df, pd.DataFrame) and not holdings_df.empty:
                        holdings_df.to_csv(l_cache, index=False)
                
                # Setup metrics
                if isinstance(holdings_df, pd.DataFrame) and not holdings_df.empty:
                    total_value = holdings_df['Value'].sum() if 'Value' in holdings_df.columns else 0
                    num_holdings = len(holdings_df)
                    
                    st.subheader("Portfolio Summary")
                    col1, col2 = st.columns(2)
                    col1.metric("Total Portfolio Value", format_currency(total_value))
                    col2.metric("Number of Holdings", num_holdings)
                
                # Setup Activity Feed
                st.markdown("---")
                st.subheader("Quarterly Activity Feed")
                if len(filings) >= 2:
                    previous_filing = filings[1]
                    
                    p_acc = previous_filing.accession_no
                    p_cache = os.path.join(CACHE_DIR, f"{cik_to_search}_{p_acc}.csv")
                    if os.path.exists(p_cache):
                        prev_holdings_df = pd.read_csv(p_cache)
                    else:
                        prev_holdings_df = previous_filing.obj().holdings
                        if isinstance(prev_holdings_df, pd.DataFrame) and not prev_holdings_df.empty:
                            prev_holdings_df.to_csv(p_cache, index=False)
                            
                    colA, colB = st.columns(2)
                    
                    with colA:
                        st.write("**Top 5 New Entries**")
                        # Top 5 new entries by dollar value
                        if isinstance(prev_holdings_df, pd.DataFrame) and not prev_holdings_df.empty and isinstance(holdings_df, pd.DataFrame):
                            new_pos = pd.DataFrame()
                            if 'Ticker' in prev_holdings_df.columns and 'Ticker' in holdings_df.columns:
                                prev_tickers = set(prev_holdings_df['Ticker'].dropna())
                                curr_tickers = set(holdings_df['Ticker'].dropna())
                                new_tickers = curr_tickers - prev_tickers
                                new_pos = holdings_df[holdings_df['Ticker'].isin(new_tickers)].copy()
                            
                            if not new_pos.empty:
                                top_5_new = new_pos.nlargest(5, 'Value')
                                top_5_new['Formatted Value'] = top_5_new['Value'].apply(format_currency)
                                if total_value > 0:
                                    top_5_new['Weight'] = (top_5_new['Value'] / total_value * 100).map("{:.2f}%".format)
                                else:
                                    top_5_new['Weight'] = "N/A"
                                top_5_new['Buy Date'] = str(latest_filing.filing_date)
                                
                                cols_to_show = [c for c in ['Ticker', 'Formatted Value', 'Weight', 'Buy Date'] if c in top_5_new.columns]
                                st.dataframe(top_5_new[cols_to_show], use_container_width=True, hide_index=True)
                            else:
                                st.info("No new entries this quarter.")
                                
                        with colB:
                            st.write("**Total Exits (Sold Out)**")
                            # Identifying Exits
                            # Note: edgartools comparison logic represents completely sold out positions. 
                            # Usually, these show up as DECREASED with current Shares=0, or SOLD_OUT if the library has that status
                            
                            # We can also find exits by looking at what was in previous but not in latest
                            prev_holdings_df = previous_filing.obj().holdings
                            
                            if isinstance(prev_holdings_df, pd.DataFrame) and not prev_holdings_df.empty and isinstance(holdings_df, pd.DataFrame):
                                # To get percentages of previous portfolio
                                prev_total = prev_holdings_df['Value'].sum() if 'Value' in prev_holdings_df.columns else 0
                                
                                prev_tickers = set(prev_holdings_df['Ticker'].dropna())
                                curr_tickers = set(holdings_df['Ticker'].dropna())
                                
                                exited_tickers = prev_tickers - curr_tickers
                                
                                if exited_tickers:
                                    exits_df = prev_holdings_df[prev_holdings_df['Ticker'].isin(exited_tickers)].copy()
                                    if prev_total > 0 and 'Value' in exits_df.columns:
                                        exits_df['Prev Weight'] = (exits_df['Value'] / prev_total * 100).map("{:.2f}%".format)
                                    else:
                                        exits_df['Prev Weight'] = "N/A"
                                    
                                    exits_df['Sell Date'] = str(latest_filing.filing_date)
                                    
                                    cols_to_show = [c for c in ['Ticker', 'Prev Weight', 'Sell Date'] if c in exits_df.columns]
                                    st.dataframe(exits_df[cols_to_show], use_container_width=True, hide_index=True)
                                else:
                                    st.info("No complete exits this quarter.")
                            else:
                                st.info("Could not reliably compute exits from previous filing structure.")
                                
                else:
                    st.info("Needs at least two filings to generate activity feed.")

            else:
                st.warning(f"No 13F-HR filings found for {selected_fund_name}.")
                
        except Exception as e:
            st.error(f"Error fetching data: {e}")
