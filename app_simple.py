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
import multi_crypto_monitor
from config import get_config, save_config, SUPPORTED_SYMBOLS, PRIMARY_SYMBOLS, DEFAULT_SYMBOL, DEFAULT_FIAT, SPREAD_LOW_THRESHOLD, SPREAD_MEDIUM_THRESHOLD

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

if 'multi_crypto_monitor' not in st.session_state:
    st.session_state.multi_crypto_monitor = multi_crypto_monitor.get_monitor_instance(st.session_state.config)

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

# Multi-Crypto Monitor Status
st.sidebar.subheader("📊 Multi-Crypto Monitor")
monitor_stats = multi_crypto_monitor.get_monitoring_stats()

if monitor_stats:
    col1, col2 = st.sidebar.columns(2)
    with col1:
        st.metric("Cycles", monitor_stats['total_cycles'])
        st.metric("Alerts", monitor_stats['alerts_triggered'])
    with col2:
        st.metric("Avg Time", f"{monitor_stats['avg_cycle_time']:.1f}s")
        st.metric("Offers/Cycle", f"{monitor_stats['avg_offers_per_cycle']:.0f}")

# Primary symbols monitoring
st.sidebar.subheader("💱 Primary Monitoring")
st.sidebar.write("**USDT** and **USDC** - Simultaneous Scanning")
st.sidebar.write(f"🔄 Cycle every **{st.session_state.config['scan_interval']}** seconds")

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
        max_value=60,
        value=st.session_state.config['scan_interval'],
        step=5
    )

with st.sidebar.expander("Spread Classification", expanded=False):
    st.write(f"🟢 **Low Spread**: < {SPREAD_LOW_THRESHOLD}% (Premium)")
    st.write(f"🟡 **Medium Spread**: {SPREAD_LOW_THRESHOLD}%-{SPREAD_MEDIUM_THRESHOLD}%")
    st.write(f"🔴 **High Spread**: > {SPREAD_MEDIUM_THRESHOLD}%")

# Update configuration
if st.sidebar.button("💾 Save Configuration"):
    st.session_state.config.update({
        'spread_threshold': spread_threshold,
        'scan_interval': scan_interval
    })
    save_config(st.session_state.config)
    st.sidebar.success("✅ Configuration saved!")

# Advanced monitoring controls
st.sidebar.subheader("🔍 Advanced Monitoring")

if st.sidebar.button("🚀 Start Multi-Crypto Monitor" if not multi_crypto_monitor.is_monitoring_active() else "⏹️ Stop Multi-Crypto Monitor"):
    if not multi_crypto_monitor.is_monitoring_active():
        success = multi_crypto_monitor.start_monitoring(st.session_state.config)
        if success:
            st.sidebar.success("🚀 Multi-Crypto Monitor started!")
            st.sidebar.info("Monitoring USDT & USDC simultaneously")
        else:
            st.sidebar.error("Failed to start monitor")
    else:
        multi_crypto_monitor.stop_monitoring()
        st.sidebar.info("⏹️ Multi-Crypto Monitor stopped")

# Active offers summary
if multi_crypto_monitor.is_monitoring_active():
    active_offers = st.session_state.multi_crypto_monitor.get_active_offers_summary()
    if active_offers:
        st.sidebar.subheader("📈 Active Offers")
        for symbol, fiat, spread_cat, count in active_offers:
            emoji = "🟢" if spread_cat == 'low' else "🟡" if spread_cat == 'medium' else "🔴"
            st.sidebar.write(f"{emoji} {symbol}: {count} {spread_cat}")

# Symbol selection (secondary)
st.sidebar.subheader("📊 Individual Analysis")
selected_symbol = st.sidebar.selectbox(
    "Select Symbol for Details",
    SUPPORTED_SYMBOLS,
    index=SUPPORTED_SYMBOLS.index(st.session_state.selected_symbol)
)

if selected_symbol != st.session_state.selected_symbol:
    st.session_state.selected_symbol = selected_symbol
    st.rerun()

# Main content
st.title("💹 P2P Trading Platform - Multi-Crypto Monitor")

# Status indicator
monitoring_status = multi_crypto_monitor.is_monitoring_active()
if monitoring_status:
    st.success("🟢 **Multi-Crypto Monitor Active** - Monitoring USDT & USDC simultaneously")
else:
    st.warning("🟡 **Multi-Crypto Monitor Inactive** - Click 'Start Multi-Crypto Monitor' in sidebar")

# Add info about reputation filter removal and new system
st.info("ℹ️ **System Updates:** Reputation filtering removed ✅ | Multi-crypto simultaneous monitoring ✅ | Spread classification: Low (<0.4%), Medium (0.4-0.8%), High (>0.8%)")

# Tabs
tab1, tab2, tab3, tab4 = st.tabs(["📊 Multi-Crypto Dashboard", "📈 Trends Analysis", "🚨 Alerts", "⚙️ System Stats"])

# Tab 1: Multi-Crypto Dashboard
with tab1:
    st.header("📊 Multi-Cryptocurrency Real-Time Dashboard")
    
    # Primary cryptocurrencies overview
    st.subheader("🎯 Primary Monitoring - USDT & USDC")
    
    col1, col2 = st.columns(2)
    
    # USDT Column
    with col1:
        st.markdown("### 💰 USDT/PEN")
        usdt_data = get_market_data('USDT', DEFAULT_FIAT)
        
        if usdt_data:
            # Classify spread and add emoji
            spread_pct = usdt_data['spread_percentage']
            if spread_pct < SPREAD_LOW_THRESHOLD:
                spread_emoji = "🟢"
                spread_label = "LOW"
            elif spread_pct <= SPREAD_MEDIUM_THRESHOLD:
                spread_emoji = "🟡"  
                spread_label = "MEDIUM"
            else:
                spread_emoji = "🔴"
                spread_label = "HIGH"
            
            # Metrics
            col1a, col1b = st.columns(2)
            with col1a:
                st.metric("Buy Price", format_currency(usdt_data['best_buy_price']))
                st.metric("Sell Price", format_currency(usdt_data['best_sell_price']))
            with col1b:
                st.metric(
                    f"{spread_emoji} Spread ({spread_label})", 
                    format_percentage(spread_pct),
                    delta=f"{format_currency(usdt_data['spread'])}"
                )
                st.metric("Total Offers", f"{usdt_data['total_buy_offers']} / {usdt_data['total_sell_offers']}")
            
            # Duration stats for USDT
            duration_stats = database.get_offer_duration_stats('USDT', DEFAULT_FIAT, 'low')
            if duration_stats['total_offers'] > 0:
                st.write(f"⏱️ **Low spread duration**: Avg {duration_stats['avg_duration']:.1f} min "
                        f"({duration_stats['total_offers']} offers analyzed)")
                
        else:
            st.error("❌ Unable to fetch USDT data")
    
    # USDC Column  
    with col2:
        st.markdown("### 💎 USDC/PEN")
        usdc_data = get_market_data('USDC', DEFAULT_FIAT)
        
        if usdc_data:
            # Classify spread and add emoji
            spread_pct = usdc_data['spread_percentage']
            if spread_pct < SPREAD_LOW_THRESHOLD:
                spread_emoji = "🟢"
                spread_label = "LOW"
            elif spread_pct <= SPREAD_MEDIUM_THRESHOLD:
                spread_emoji = "🟡"
                spread_label = "MEDIUM"
            else:
                spread_emoji = "🔴"
                spread_label = "HIGH"
            
            # Metrics
            col2a, col2b = st.columns(2)
            with col2a:
                st.metric("Buy Price", format_currency(usdc_data['best_buy_price']))
                st.metric("Sell Price", format_currency(usdc_data['best_sell_price']))
            with col2b:
                st.metric(
                    f"{spread_emoji} Spread ({spread_label})", 
                    format_percentage(spread_pct),
                    delta=f"{format_currency(usdc_data['spread'])}"
                )
                st.metric("Total Offers", f"{usdc_data['total_buy_offers']} / {usdc_data['total_sell_offers']}")
            
            # Duration stats for USDC
            duration_stats = database.get_offer_duration_stats('USDC', DEFAULT_FIAT, 'low')
            if duration_stats['total_offers'] > 0:
                st.write(f"⏱️ **Low spread duration**: Avg {duration_stats['avg_duration']:.1f} min "
                        f"({duration_stats['total_offers']} offers analyzed)")
                        
        else:
            st.error("❌ Unable to fetch USDC data")
    
    # Quick actions for both
    st.subheader("🔗 Quick Actions")
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        if usdt_data and st.button("🛒 USDT Buy Offer", key="usdt_buy"):
            st.markdown(f"**[USDT Buy Offer]({usdt_data['best_buy_link']})**")
    with col2:
        if usdt_data and st.button("💰 USDT Sell Offer", key="usdt_sell"):
            st.markdown(f"**[USDT Sell Offer]({usdt_data['best_sell_link']})**")
    with col3:
        if usdc_data and st.button("🛒 USDC Buy Offer", key="usdc_buy"):
            st.markdown(f"**[USDC Buy Offer]({usdc_data['best_buy_link']})**")
    with col4:
        if usdc_data and st.button("💰 USDC Sell Offer", key="usdc_sell"):
            st.markdown(f"**[USDC Sell Offer]({usdc_data['best_sell_link']})**")
    
    # Individual symbol details (existing functionality)
    st.subheader(f"📋 Detailed View - {st.session_state.selected_symbol}/PEN")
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
                    st.dataframe(pd.DataFrame(buy_offers_data), width='stretch')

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
                    st.dataframe(pd.DataFrame(sell_offers_data), width='stretch')

    else:
        st.error("❌ Unable to fetch market data. Please check your connection and try again.")

    # Auto-refresh
    if st.session_state.monitoring_active:
        time.sleep(st.session_state.config['scan_interval'])
        st.rerun()

# Tab 2: Trends Analysis
with tab2:
    st.header("📈 Trends Analysis - Hourly Patterns")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("💰 USDT Trends")
        usdt_trends = database.get_hourly_trends('USDT', DEFAULT_FIAT)
        if not usdt_trends.empty:
            st.write("**Hourly Average Spreads:**")
            usdt_trends['hour'] = usdt_trends['hour'].astype(str) + ":00"
            st.dataframe(usdt_trends[['hour', 'avg_spread', 'min_spread', 'low_spread_count']], width='stretch')
            
            # Find best hours
            best_hours = usdt_trends.nsmallest(3, 'avg_spread')['hour'].tolist()
            st.write(f"🕐 **Best Hours**: {', '.join(best_hours)}")
        else:
            st.info("No USDT trend data available yet. Data will appear after monitoring for some time.")
    
    with col2:
        st.subheader("💎 USDC Trends")
        usdc_trends = database.get_hourly_trends('USDC', DEFAULT_FIAT)
        if not usdc_trends.empty:
            st.write("**Hourly Average Spreads:**")
            usdc_trends['hour'] = usdc_trends['hour'].astype(str) + ":00"
            st.dataframe(usdc_trends[['hour', 'avg_spread', 'min_spread', 'low_spread_count']], width='stretch')
            
            # Find best hours
            best_hours = usdc_trends.nsmallest(3, 'avg_spread')['hour'].tolist()
            st.write(f"🕐 **Best Hours**: {', '.join(best_hours)}")
        else:
            st.info("No USDC trend data available yet. Data will appear after monitoring for some time.")

# Tab 3: Alerts
with tab3:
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
    
    # Alert configuration
    st.subheader("⚙️ Alert Configuration")
    col1, col2 = st.columns(2)
    with col1:
        st.write("**Current Thresholds:**")
        st.write(f"🟢 Low Spread Alert: < {SPREAD_LOW_THRESHOLD}%")
        st.write(f"📊 Spread Alert: < {spread_threshold}%")
    with col2:
        st.write("**Alert Methods:**")
        st.write("✅ Dashboard notifications")
        st.write("⏳ Telegram alerts (coming soon)")

# Tab 4: System Stats
with tab4:
    st.header("⚙️ System Statistics")
    
    # Monitor stats
    monitor_stats = multi_crypto_monitor.get_monitoring_stats()
    if monitor_stats:
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total Cycles", monitor_stats['total_cycles'])
            st.metric("Monitoring Status", "🟢 Active" if monitor_stats['running'] else "🔴 Inactive")
        
        with col2:
            st.metric("Avg Cycle Time", f"{monitor_stats['avg_cycle_time']:.1f}s")
            st.metric("Uptime", f"{monitor_stats['uptime_minutes']:.0f} min")
        
        with col3:
            st.metric("Total Offers", monitor_stats['total_offers_tracked'])
            st.metric("Offers/Cycle", f"{monitor_stats['avg_offers_per_cycle']:.0f}")
        
        with col4:
            st.metric("Alerts Triggered", monitor_stats['alerts_triggered'])
            st.metric("Alert Rate", f"{(monitor_stats['alerts_triggered']/max(1,monitor_stats['total_cycles']))*100:.1f}%")
    
    # Database stats
    st.subheader("💾 Database Statistics")
    try:
        import sqlite3
        conn = sqlite3.connect('p2p_trading_platform.db')
        cursor = conn.cursor()
        
        # Get table counts
        cursor.execute("SELECT COUNT(*) FROM market_data_minute")
        minute_records = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM offer_tracking")
        tracked_offers = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM offer_tracking WHERE status = 'active'")
        active_offers = cursor.fetchone()[0]
        
        conn.close()
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Minute Records", f"{minute_records:,}")
        with col2:
            st.metric("Offers Tracked", f"{tracked_offers:,}")
        with col3:
            st.metric("Currently Active", f"{active_offers:,}")
            
    except Exception as e:
        st.error(f"Database stats unavailable: {e}")
    
    # Performance metrics
    st.subheader("📊 Performance Metrics")
    col1, col2 = st.columns(2)
    
    with col1:
        st.write("**System Configuration:**")
        st.write(f"🔄 Scan Interval: {st.session_state.config['scan_interval']}s")
        st.write(f"📄 Pages per Symbol: {st.session_state.config['max_pages']}")
        st.write(f"📊 Rows per Page: {st.session_state.config['rows_per_page']}")
    
    with col2:
        st.write("**Monitoring Scope:**")
        st.write(f"💰 Primary Symbols: {', '.join(PRIMARY_SYMBOLS)}")
        st.write(f"🌍 Fiat Currency: {DEFAULT_FIAT}")
        st.write(f"📊 Total Symbols Available: {len(SUPPORTED_SYMBOLS)}")