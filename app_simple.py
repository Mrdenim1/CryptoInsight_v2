import streamlit as st
import pandas as pd
import time
from datetime import datetime, timedelta
import logging
import numpy as np

# Local imports
import binance_api
import database
import technical_analysis
import trading_simulator
import alert_system
from config import get_config, save_config, SUPPORTED_SYMBOLS, DEFAULT_SYMBOL, DEFAULT_FIAT

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize database
database.init_db()

# Page configuration
st.set_page_config(
    page_title="P2P Trading Platform",
    page_icon="💹",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if 'config' not in st.session_state:
    st.session_state.config = get_config()

if 'selected_symbol' not in st.session_state:
    st.session_state.selected_symbol = DEFAULT_SYMBOL

if 'monitoring_active' not in st.session_state:
    st.session_state.monitoring_active = False

if 'simulator' not in st.session_state:
    st.session_state.simulator = trading_simulator.TradingSimulator()

if 'alert_system' not in st.session_state:
    st.session_state.alert_system = alert_system.AlertSystem(
        confidence_threshold=st.session_state.config['technical_indicators']['confidence_threshold']
    )

if 'technical_analyzer' not in st.session_state:
    st.session_state.technical_analyzer = technical_analysis.TechnicalAnalyzer(
        rsi_period=st.session_state.config['technical_indicators']['rsi_period'],
        ma_short=st.session_state.config['technical_indicators']['ma_short_period'],
        ma_long=st.session_state.config['technical_indicators']['ma_long_period'],
        volatility_period=st.session_state.config['technical_indicators']['volatility_period']
    )

# Helper functions
@st.cache_data(ttl=30)  # Cache for 30 seconds
def get_market_data(symbol, fiat):
    """Get current market data without reputation filtering"""
    try:
        market_summary = binance_api.get_market_summary(
            symbol=symbol,
            fiat=fiat,
            rows_per_page=st.session_state.config['rows_per_page'],
            max_pages=st.session_state.config['max_pages'],
            page_delay=st.session_state.config['page_delay']
        )

        if market_summary:
            # Save to database
            database.save_market_data(market_summary)

        return market_summary
    except Exception as e:
        logger.error(f"Error getting market data: {e}")
        return {}

def get_historical_data(symbol, fiat, hours):
    """Get historical market data"""
    return database.get_market_history(symbol, fiat, hours)

def format_currency(value, currency="PEN"):
    """Format currency values"""
    return f"{value:,.3f} {currency}"

def format_percentage(value):
    """Format percentage values"""
    return f"{value:.2f}%"

# Sidebar
st.sidebar.title("🎛️ Control Panel")

# Symbol selection
st.sidebar.subheader("💱 Cryptocurrency")
selected_symbol = st.sidebar.selectbox(
    "Select Symbol",
    SUPPORTED_SYMBOLS,
    index=SUPPORTED_SYMBOLS.index(st.session_state.selected_symbol)
)

if selected_symbol != st.session_state.selected_symbol:
    st.session_state.selected_symbol = selected_symbol
    st.rerun()

# Configuration panel
st.sidebar.subheader("⚙️ Configuration")

with st.sidebar.expander("Trading Parameters", expanded=False):
    spread_threshold = st.slider(
        "Spread Alert Threshold (%)",
        min_value=0.1,
        max_value=5.0,
        value=st.session_state.config['spread_threshold'],
        step=0.1
    )

    scan_interval = st.slider(
        "Scan Interval (seconds)",
        min_value=10,
        max_value=300,
        value=st.session_state.config['scan_interval'],
        step=10
    )

# Update configuration
if st.sidebar.button("💾 Save Configuration"):
    st.session_state.config.update({
        'spread_threshold': spread_threshold,
        'scan_interval': scan_interval
    })
    save_config(st.session_state.config)
    st.sidebar.success("✅ Configuration saved!")

# Monitoring controls
st.sidebar.subheader("🔍 Monitoring")
if st.sidebar.button("▶️ Start Monitoring" if not st.session_state.monitoring_active else "⏸️ Stop Monitoring"):
    st.session_state.monitoring_active = not st.session_state.monitoring_active
    if st.session_state.monitoring_active:
        st.sidebar.success("🔍 Monitoring started!")
    else:
        st.sidebar.info("⏸️ Monitoring stopped!")

# Main content
st.title("💹 P2P Trading Platform")
st.markdown(f"### Monitoring: **{st.session_state.selected_symbol}/{DEFAULT_FIAT}**")

# Add info about reputation filter removal
st.info("ℹ️ **Update:** Reputation filtering has been removed. All offers are now displayed regardless of merchant reputation to provide complete market visibility.")

# Tabs
tab1, tab2 = st.tabs(["📊 Dashboard", "🚨 Alerts"])

# Tab 1: Dashboard
with tab1:
    st.header("📊 Real-Time Market Dashboard")

    # Get current market data
    market_data = get_market_data(st.session_state.selected_symbol, DEFAULT_FIAT)

    if market_data:
        # Current market metrics
        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.metric(
                "Best Buy Price",
                format_currency(market_data['best_buy_price']),
                delta=None
            )

        with col2:
            st.metric(
                "Best Sell Price",
                format_currency(market_data['best_sell_price']),
                delta=None
            )

        with col3:
            spread_color = "normal" if market_data['spread_percentage'] > spread_threshold else "inverse"
            st.metric(
                "Spread",
                format_percentage(market_data['spread_percentage']),
                delta=f"{format_currency(market_data['spread'])}",
                delta_color=spread_color
            )

        with col4:
            st.metric(
                "Total Offers",
                f"{market_data['total_buy_offers']} / {market_data['total_sell_offers']}",
                delta="Buy / Sell"
            )

        # Quick action buttons
        st.subheader("🔗 Quick Actions")
        col1, col2, col3 = st.columns(3)

        with col1:
            if st.button("🛒 View Best Buy Offer", key="buy_offer"):
                st.markdown(f"**[Open Binance P2P Buy Offer]({market_data['best_buy_link']})**")

        with col2:
            if st.button("💰 View Best Sell Offer", key="sell_offer"):
                st.markdown(f"**[Open Binance P2P Sell Offer]({market_data['best_sell_link']})**")

        with col3:
            if st.button("📊 Track Current Spread", key="track_spread"):
                st.success("✅ Spread tracked!")

        # Market summary
        st.subheader("📊 Market Summary")
        
        col1, col2 = st.columns(2)
        with col1:
            st.write("**📈 Buy Volume:**")
            st.write(f"Total: {market_data.get('total_buy_volume', 0):,.0f}")
            
        with col2:
            st.write("**📉 Sell Volume:**")
            st.write(f"Total: {market_data.get('total_sell_volume', 0):,.0f}")

        # Recent offers table
        st.subheader("📋 Recent Offers - All Merchants Included")
        st.write("*Reputation filter has been removed - showing all available offers*")

        if market_data.get('all_buy_offers') and market_data.get('all_sell_offers'):
            col1, col2 = st.columns(2)

            with col1:
                st.write("**🟢 Best Buy Offers**")
                buy_offers_data = []
                for offer in market_data['all_buy_offers'][:10]:  # Show more offers since we're not filtering
                    adv = offer.get('adv', offer)
                    advertiser = offer.get('advertiser', {})
                    buy_offers_data.append({
                        'Price': float(adv.get('price', 0)),
                        'Amount': f"{float(adv.get('minSingleTransAmount', 0)):,.0f} - {float(adv.get('dynamicMaxSingleTransAmount', 0)):,.0f}",
                        'Merchant': advertiser.get('nickName', 'Unknown'),
                        'Reputation': f"{float(advertiser.get('orderCompleteRate', 0)):.1f}%"
                    })

                if buy_offers_data:
                    st.dataframe(pd.DataFrame(buy_offers_data), use_container_width=True)

            with col2:
                st.write("**🔴 Best Sell Offers**")
                sell_offers_data = []
                for offer in market_data['all_sell_offers'][:10]:  # Show more offers since we're not filtering
                    adv = offer.get('adv', offer)
                    advertiser = offer.get('advertiser', {})
                    sell_offers_data.append({
                        'Price': float(adv.get('price', 0)),
                        'Amount': f"{float(adv.get('minSingleTransAmount', 0)):,.0f} - {float(adv.get('dynamicMaxSingleTransAmount', 0)):,.0f}",
                        'Merchant': advertiser.get('nickName', 'Unknown'),
                        'Reputation': f"{float(advertiser.get('orderCompleteRate', 0)):.1f}%"
                    })

                if sell_offers_data:
                    st.dataframe(pd.DataFrame(sell_offers_data), use_container_width=True)

    else:
        st.error("❌ Unable to fetch market data. Please check your connection and try again.")

    # Auto-refresh
    if st.session_state.monitoring_active:
        time.sleep(st.session_state.config['scan_interval'])
        st.rerun()

# Tab 2: Alerts
with tab2:
    st.header("🚨 Alert System")
    
    alert_summary = st.session_state.alert_system.get_alert_summary()
    
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Total Alerts", alert_summary['total_alerts'])
    with col2:
        st.metric("Unacknowledged", alert_summary['unacknowledged'])
    with col3:
        st.metric("Recent (24h)", alert_summary['recent_alerts'])
    
    # Recent alerts
    st.subheader("📋 Recent Alerts")
    alerts = st.session_state.alert_system.get_alerts()
    
    if alerts:
        for alert in alerts:
            status = "🔴" if not alert['acknowledged'] else "✅"
            st.write(f"{status} **{alert['type']}** - {alert['message']} (*{alert['timestamp'].strftime('%H:%M:%S')}*)")
    else:
        st.info("No alerts generated yet.")