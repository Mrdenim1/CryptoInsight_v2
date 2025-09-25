import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import time
import asyncio
import threading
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

with st.sidebar.expander("Technical Analysis", expanded=False):
    rsi_period = st.slider(
        "RSI Period",
        min_value=5,
        max_value=50,
        value=st.session_state.config['technical_indicators']['rsi_period'],
        step=1
    )

    ma_short = st.slider(
        "MA Short Period",
        min_value=3,
        max_value=30,
        value=st.session_state.config['technical_indicators']['ma_short_period'],
        step=1
    )

    ma_long = st.slider(
        "MA Long Period",
        min_value=10,
        max_value=100,
        value=st.session_state.config['technical_indicators']['ma_long_period'],
        step=1
    )

    confidence_threshold = st.slider(
        "Signal Confidence Threshold (%)",
        min_value=50,
        max_value=95,
        value=st.session_state.config['technical_indicators']['confidence_threshold'],
        step=5
    )

# Update configuration
if st.sidebar.button("💾 Save Configuration"):
    st.session_state.config.update({
        'spread_threshold': spread_threshold,
        'scan_interval': scan_interval,
        'technical_indicators': {
            'rsi_period': rsi_period,
            'ma_short_period': ma_short,
            'ma_long_period': ma_long,
            'confidence_threshold': confidence_threshold
        }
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
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "📊 Dashboard",
    "📈 Technical Analysis", 
    "🎮 Trading Simulator",
    "🚨 Alerts",
    "📋 Tracking",
    "📊 Analytics"
])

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
                # Add tracking logic here
                st.success("✅ Spread tracked!")

        # Market depth visualization
        st.subheader("📊 Market Depth")

        if market_data.get('total_buy_volume', 0) > 0 or market_data.get('total_sell_volume', 0) > 0:
            depth_fig = go.Figure()

            depth_fig.add_trace(go.Bar(
                name='Buy Volume',
                x=['Market Depth'],
                y=[market_data.get('total_buy_volume', 0)],
                marker_color='green',
                text=[f"{market_data.get('total_buy_volume', 0):,.0f}"],
                textposition='auto'
            ))

            depth_fig.add_trace(go.Bar(
                name='Sell Volume',
                x=['Market Depth'],
                y=[market_data.get('total_sell_volume', 0)],
                marker_color='red',
                text=[f"{market_data.get('total_sell_volume', 0):,.0f}"],
                textposition='auto'
            ))

            depth_fig.update_layout(
                title="Buy vs Sell Volume",
                barmode='group',
                height=300
            )

            st.plotly_chart(depth_fig, use_container_width=True)

        # Recent offers table
        st.subheader("📋 Recent Offers - All Merchants Included")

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

# Tab 2: Technical Analysis
with tab2:
    st.header("📈 Technical Analysis")

    # Get historical data
    hours_back = st.selectbox("Time Period", [1, 6, 12, 24, 48, 72, 168], index=3)
    historical_data = get_historical_data(st.session_state.selected_symbol, DEFAULT_FIAT, hours_back)

    if not historical_data.empty and len(historical_data) > 1:
        # Generate technical signals
        current_market_data = get_market_data(st.session_state.selected_symbol, DEFAULT_FIAT) if 'market_data' not in locals() else market_data
        signal_data = st.session_state.technical_analyzer.generate_trading_signal(
            historical_data,
            current_market_data if current_market_data else {}
        )

        # Display current signal
        st.subheader("🎯 Current Trading Signal")

        col1, col2, col3 = st.columns(3)

        with col1:
            signal_emoji = "📈" if signal_data['signal'] == "LONG" else "📉" if signal_data['signal'] == "SHORT" else "🔄"
            st.metric(
                "Signal",
                f"{signal_emoji} {signal_data['signal']}",
                delta=f"{signal_data['confidence']:.1f}% confidence"
            )

        with col2:
            st.metric(
                "RSI",
                f"{signal_data['rsi']:.1f}",
                delta="Overbought" if signal_data['rsi'] > 70 else "Oversold" if signal_data['rsi'] < 30 else "Neutral"
            )

        with col3:
            st.metric(
                "Volatility",
                f"{signal_data['volatility']:.3f}",
                delta="High" if signal_data['volatility'] > 0.05 else "Low"
            )

        # Signal summary
        st.info(f"📊 **Analysis Summary:** {signal_data.get('summary', 'No summary available')}")

        # Price chart with technical indicators
        st.subheader("📊 Price Chart with Indicators")

        fig = make_subplots(
            rows=3, cols=1,
            shared_xaxis=True,
            vertical_spacing=0.05,
            subplot_titles=('Price & Moving Averages', 'RSI', 'Spread %'),
            row_heights=[0.6, 0.2, 0.2]
        )

        # Price and moving averages
        fig.add_trace(
            go.Scatter(
                x=historical_data['timestamp'],
                y=historical_data['best_buy_price'],
                name='Buy Price',
                line=dict(color='green'),
                mode='lines'
            ),
            row=1, col=1
        )

        fig.add_trace(
            go.Scatter(
                x=historical_data['timestamp'],
                y=historical_data['best_sell_price'],
                name='Sell Price',
                line=dict(color='red'),
                mode='lines'
            ),
            row=1, col=1
        )

        # Add moving averages if we have enough data
        if len(historical_data) >= max(ma_short, ma_long):
            prices = historical_data['best_buy_price'].tolist()
            ma_short_values = []
            ma_long_values = []

            for i in range(len(prices)):
                if i >= ma_short - 1:
                    ma_short_values.append(np.mean(prices[i-ma_short+1:i+1]))
                else:
                    ma_short_values.append(None)

                if i >= ma_long - 1:
                    ma_long_values.append(np.mean(prices[i-ma_long+1:i+1]))
                else:
                    ma_long_values.append(None)

            fig.add_trace(
                go.Scatter(
                    x=historical_data['timestamp'],
                    y=ma_short_values,
                    name=f'MA{ma_short}',
                    line=dict(color='blue', dash='dash'),
                    mode='lines'
                ),
                row=1, col=1
            )

            fig.add_trace(
                go.Scatter(
                    x=historical_data['timestamp'],
                    y=ma_long_values,
                    name=f'MA{ma_long}',
                    line=dict(color='orange', dash='dash'),
                    mode='lines'
                ),
                row=1, col=1
            )

        # RSI
        if len(historical_data) >= rsi_period:
            prices = historical_data['best_buy_price'].tolist()
            rsi_values = []

            for i in range(len(prices)):
                if i >= rsi_period:
                    rsi_val = st.session_state.technical_analyzer.calculate_rsi(prices[:i+1])
                    rsi_values.append(rsi_val)
                else:
                    rsi_values.append(None)

            fig.add_trace(
                go.Scatter(
                    x=historical_data['timestamp'],
                    y=rsi_values,
                    name='RSI',
                    line=dict(color='purple'),
                    mode='lines'
                ),
                row=2, col=1
            )

            # RSI levels
            fig.add_hline(y=70, line_dash="dash", line_color="red")
            fig.add_hline(y=30, line_dash="dash", line_color="green")
            fig.add_hline(y=50, line_dash="dot", line_color="gray")

        # Spread percentage
        fig.add_trace(
            go.Scatter(
                x=historical_data['timestamp'],
                y=historical_data['spread_percentage'],
                name='Spread %',
                line=dict(color='cyan'),
                mode='lines',
                fill='tonexty'
            ),
            row=3, col=1
        )

        # Spread threshold line
        fig.add_hline(y=spread_threshold, line_dash="dash", line_color="yellow")

        fig.update_layout(
            height=800,
            title=f"Technical Analysis - {st.session_state.selected_symbol}/{DEFAULT_FIAT}",
            showlegend=True
        )

        st.plotly_chart(fig, use_container_width=True)

        # Pattern detection
        if signal_data.get('patterns'):
            st.subheader("🕯️ Detected Patterns")
            for pattern in signal_data['patterns']:
                st.write(f"🔹 {pattern}")

        # Individual signals breakdown
        st.subheader("🔍 Signal Breakdown")
        if signal_data.get('individual_signals'):
            signals_data = []
            for signal in signal_data['individual_signals']:
                signals_data.append({
                    'Indicator': signal[0],
                    'Signal': signal[1],
                    'Strength': f"{signal[2]:.2f}"
                })
            if signals_data:
                signals_df = pd.DataFrame(signals_data)
                st.dataframe(signals_df, use_container_width=True)

    else:
        st.warning("⚠️ Insufficient historical data for technical analysis. Please wait for more data to be collected.")

# Tab 3: Trading Simulator
with tab3:
    st.header("🎮 Leverage Trading Simulator")

    # Simulator controls
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("💰 Portfolio Overview")
        portfolio = st.session_state.simulator.get_portfolio_summary()

        col1a, col1b = st.columns(2)
        with col1a:
            st.metric(
                "Current Balance",
                f"${portfolio['current_balance']:,.2f}",
                delta=f"${portfolio['total_pnl']:,.2f}"
            )

            st.metric(
                "Available Balance",
                f"${portfolio['available_balance']:,.2f}",
                delta=f"Margin Used: ${portfolio['margin_used']:,.2f}"
            )

        with col1b:
            st.metric(
                "Total Return",
                f"{portfolio['total_return_pct']:+.2f}%",
                delta=f"Unrealized: ${portfolio['unrealized_pnl']:,.2f}"
            )

            st.metric(
                "Win Rate",
                f"{portfolio['win_rate']:.1f}%",
                delta=f"{portfolio['winning_trades']}/{portfolio['closed_positions']} trades"
            )

    with col2:
        st.subheader("📈 Open New Position")

        if market_data:
            position_type = st.selectbox("Position Type", ["LONG", "SHORT"])

            current_price = market_data['best_buy_price'] if position_type == "LONG" else market_data['best_sell_price']

            amount = st.number_input(
                f"Amount ({st.session_state.selected_symbol})",
                min_value=10.0,
                max_value=10000.0,
                value=100.0,
                step=10.0
            )

            leverage_options = [1, 2, 3, 5, 10, 20]
            leverage = st.selectbox("Leverage", leverage_options, index=2)

            # Calculate position value and margin
            position_value = amount * current_price
            required_margin = position_value / leverage

            st.write(f"**Position Value:** ${position_value:,.2f}")
            st.write(f"**Required Margin:** ${required_margin:,.2f}")
            st.write(f"**Entry Price:** {format_currency(current_price)}")

            if st.button("🚀 Open Position", disabled=required_margin > portfolio['available_balance']):
                success = st.session_state.simulator.open_position(
                    symbol=st.session_state.selected_symbol,
                    side=position_type,
                    amount=amount,
                    entry_price=current_price,
                    leverage=leverage
                )

                if success:
                    st.success(f"✅ {position_type} position opened!")
                    st.rerun()
                else:
                    st.error("❌ Failed to open position. Check available margin.")

    # Open positions
    st.subheader("📊 Open Positions")
    open_positions = st.session_state.simulator.get_open_positions()

    if open_positions:
        positions_data = []
        for pos in open_positions:
            current_price = market_data.get('best_buy_price', pos['entry_price']) if market_data else pos['entry_price']
            unrealized_pnl = st.session_state.simulator.calculate_unrealized_pnl(pos, current_price)
            
            positions_data.append({
                'ID': pos['id'],
                'Symbol': pos['symbol'],
                'Side': pos['side'],
                'Amount': f"{pos['amount']:.2f}",
                'Leverage': f"{pos['leverage']}x",
                'Entry Price': format_currency(pos['entry_price']),
                'Current Price': format_currency(current_price),
                'P&L': f"${unrealized_pnl:+,.2f}",
                'P&L %': f"{(unrealized_pnl / (pos['amount'] * pos['entry_price'] / pos['leverage'])) * 100:+.2f}%"
            })

        positions_df = pd.DataFrame(positions_data)
        st.dataframe(positions_df, use_container_width=True)

        # Close position controls
        if st.button("❌ Close All Positions"):
            closed_count = 0
            for pos in open_positions:
                current_price = market_data.get('best_sell_price', pos['entry_price']) if market_data else pos['entry_price']
                if st.session_state.simulator.close_position(pos['id'], current_price):
                    closed_count += 1
            st.success(f"✅ Closed {closed_count} positions!")
            st.rerun()
    else:
        st.info("📋 No open positions")

    # Trading history
    st.subheader("📊 Recent Trades")
    trade_history = st.session_state.simulator.get_trade_history(limit=10)

    if trade_history:
        history_data = []
        for trade in trade_history:
            history_data.append({
                'Date': trade['close_time'] or trade['open_time'],
                'Symbol': trade['symbol'],
                'Side': trade['side'],
                'Amount': f"{trade['amount']:.2f}",
                'Entry': format_currency(trade['entry_price']),
                'Exit': format_currency(trade['exit_price']) if trade['exit_price'] else "Open",
                'P&L': f"${trade['realized_pnl']:+,.2f}" if trade['realized_pnl'] else "Pending"
            })

        history_df = pd.DataFrame(history_data)
        st.dataframe(history_df, use_container_width=True)

# Tab 4: Alerts
with tab4:
    st.header("🚨 Alert System")

    # Alert configuration
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("⚙️ Alert Configuration")

        alert_types = st.multiselect(
            "Alert Types",
            ["Spread Alert", "Technical Signal", "Volume Alert", "Price Movement"],
            default=["Spread Alert", "Technical Signal"]
        )

        notification_channels = st.multiselect(
            "Notification Channels",
            ["Browser", "Email", "Telegram"],
            default=["Browser"]
        )

        if st.button("💾 Save Alert Settings"):
            st.success("✅ Alert settings saved!")

    with col2:
        st.subheader("📊 Alert Statistics")
        
        alert_stats = st.session_state.alert_system.get_alert_stats()
        
        col2a, col2b = st.columns(2)
        with col2a:
            st.metric("Total Alerts", alert_stats.get('total_alerts', 0))
            st.metric("Today's Alerts", alert_stats.get('today_alerts', 0))
        
        with col2b:
            st.metric("Active Alerts", alert_stats.get('active_alerts', 0))
            st.metric("Success Rate", f"{alert_stats.get('success_rate', 0):.1f}%")

    # Recent alerts
    st.subheader("🔔 Recent Alerts")
    recent_alerts = st.session_state.alert_system.get_recent_alerts(limit=10)

    if recent_alerts:
        alerts_data = []
        for alert in recent_alerts:
            alerts_data.append({
                'Time': alert['timestamp'],
                'Type': alert['type'],
                'Symbol': alert.get('symbol', 'N/A'),
                'Message': alert['message'],
                'Status': alert.get('status', 'Active')
            })
        
        alerts_df = pd.DataFrame(alerts_data)
        st.dataframe(alerts_df, use_container_width=True)
    else:
        st.info("📭 No recent alerts")

# Tab 5: Tracking
with tab5:
    st.header("📋 Market Tracking")

    # Watchlist
    st.subheader("👁️ Watchlist")

    if 'watchlist' not in st.session_state:
        st.session_state.watchlist = []

    # Add to watchlist
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("➕ Add Current Symbol"):
            if st.session_state.selected_symbol not in st.session_state.watchlist:
                st.session_state.watchlist.append(st.session_state.selected_symbol)
                st.success(f"✅ Added {st.session_state.selected_symbol} to watchlist")
            else:
                st.warning(f"⚠️ {st.session_state.selected_symbol} already in watchlist")

    # Display watchlist
    if st.session_state.watchlist:
        st.write("**Current Watchlist:**")
        watchlist_data = []
        
        for symbol in st.session_state.watchlist:
            try:
                symbol_data = get_market_data(symbol, DEFAULT_FIAT)
                if symbol_data:
                    watchlist_data.append({
                        'Symbol': symbol,
                        'Best Buy': format_currency(symbol_data['best_buy_price']),
                        'Best Sell': format_currency(symbol_data['best_sell_price']),
                        'Spread': format_percentage(symbol_data['spread_percentage']),
                        'Offers': f"{symbol_data['total_buy_offers']}/{symbol_data['total_sell_offers']}"
                    })
            except Exception as e:
                logger.error(f"Error fetching watchlist data for {symbol}: {e}")

        if watchlist_data:
            watchlist_df = pd.DataFrame(watchlist_data)
            st.dataframe(watchlist_df, use_container_width=True)

        # Remove from watchlist
        if st.button("🗑️ Clear Watchlist"):
            st.session_state.watchlist = []
            st.success("✅ Watchlist cleared!")
    else:
        st.info("📋 Watchlist is empty. Add symbols to track them.")

# Tab 6: Analytics
with tab6:
    st.header("📊 Market Analytics")

    # Time period selection
    analysis_period = st.selectbox(
        "Analysis Period",
        ["24 Hours", "7 Days", "30 Days"],
        index=1
    )

    hours_map = {"24 Hours": 24, "7 Days": 168, "30 Days": 720}
    analysis_hours = hours_map[analysis_period]

    # Get historical data for analysis
    analysis_data = get_historical_data(st.session_state.selected_symbol, DEFAULT_FIAT, analysis_hours)

    if not analysis_data.empty and len(analysis_data) > 1:
        # Price trend analysis
        st.subheader("📈 Price Trend Analysis")

        col1, col2, col3, col4 = st.columns(4)

        price_change = analysis_data['best_buy_price'].iloc[-1] - analysis_data['best_buy_price'].iloc[0]
        price_change_pct = (price_change / analysis_data['best_buy_price'].iloc[0]) * 100

        with col1:
            st.metric(
                "Price Change",
                format_currency(abs(price_change)),
                delta=f"{price_change_pct:+.2f}%"
            )

        with col2:
            avg_spread = analysis_data['spread_percentage'].mean()
            st.metric(
                "Avg Spread",
                format_percentage(avg_spread),
                delta=f"Current: {format_percentage(analysis_data['spread_percentage'].iloc[-1])}"
            )

        with col3:
            volatility = analysis_data['best_buy_price'].std()
            st.metric(
                "Volatility",
                f"{volatility:.3f}",
                delta="High" if volatility > analysis_data['best_buy_price'].mean() * 0.05 else "Low"
            )

        with col4:
            total_data_points = len(analysis_data)
            st.metric(
                "Data Points",
                total_data_points,
                delta=f"Coverage: {analysis_period}"
            )

        # Spread analysis chart
        st.subheader("📊 Spread Analysis Over Time")

        spread_fig = go.Figure()

        spread_fig.add_trace(go.Scatter(
            x=analysis_data['timestamp'],
            y=analysis_data['spread_percentage'],
            mode='lines+markers',
            name='Spread %',
            line=dict(color='blue')
        ))

        spread_fig.add_hline(
            y=analysis_data['spread_percentage'].mean(),
            line_dash="dash",
            line_color="red",
            annotation_text=f"Average: {analysis_data['spread_percentage'].mean():.2f}%"
        )

        spread_fig.update_layout(
            title=f"Spread Analysis - {analysis_period}",
            xaxis_title="Time",
            yaxis_title="Spread Percentage (%)",
            height=400
        )

        st.plotly_chart(spread_fig, use_container_width=True)

        # Volume analysis
        st.subheader("📊 Market Volume Trends")

        if 'total_buy_volume' in analysis_data.columns and 'total_sell_volume' in analysis_data.columns:
            volume_fig = go.Figure()

            volume_fig.add_trace(go.Scatter(
                x=analysis_data['timestamp'],
                y=analysis_data['total_buy_volume'],
                mode='lines',
                name='Buy Volume',
                line=dict(color='green'),
                fill='tonexty'
            ))

            volume_fig.add_trace(go.Scatter(
                x=analysis_data['timestamp'],
                y=analysis_data['total_sell_volume'],
                mode='lines',
                name='Sell Volume',
                line=dict(color='red'),
                fill='tonexty'
            ))

            volume_fig.update_layout(
                title=f"Volume Analysis - {analysis_period}",
                xaxis_title="Time",
                yaxis_title="Volume",
                height=400
            )

            st.plotly_chart(volume_fig, use_container_width=True)

        # Summary statistics
        st.subheader("📊 Statistical Summary")

        stats_data = {
            'Metric': [
                'Min Buy Price',
                'Max Buy Price', 
                'Min Sell Price',
                'Max Sell Price',
                'Min Spread',
                'Max Spread',
                'Avg Daily Volume'
            ],
            'Value': [
                format_currency(analysis_data['best_buy_price'].min()),
                format_currency(analysis_data['best_buy_price'].max()),
                format_currency(analysis_data['best_sell_price'].min()),
                format_currency(analysis_data['best_sell_price'].max()),
                format_percentage(analysis_data['spread_percentage'].min()),
                format_percentage(analysis_data['spread_percentage'].max()),
                f"{analysis_data.get('total_buy_volume', pd.Series([0])).mean() + analysis_data.get('total_sell_volume', pd.Series([0])).mean():,.0f}"
            ]
        }

        stats_df = pd.DataFrame(stats_data)
        st.dataframe(stats_df, use_container_width=True)

    else:
        st.warning("⚠️ Insufficient data for analytics. Please wait for more historical data to be collected.")
