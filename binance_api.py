import requests
import logging
import time
import random
from typing import List, Dict, Any, Optional
from config import BINANCE_P2P_URL, BINANCE_ADVERTISER_URL, BINANCE_MARKET_URL

logger = logging.getLogger(__name__)

def fetch_offers(symbol: str = "USDT", fiat: str = "PEN", side: str = "BUY",
                 rows: int = 10, page: int = 1) -> List[Dict[str, Any]]:
    """
    Fetch a single page of P2P offers without reputation filtering.
    """
    payload = {
        "asset": symbol,
        "fiat": fiat,
        "tradeType": side,
        "rows": rows,
        "page": page,
        "payTypes": [],
        "countries": [],
        "publisherType": None,
        "merchantCheck": False
    }
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (compatible; p2p-monitor/1.0)"
    }

    try:
        response = requests.post(BINANCE_P2P_URL, json=payload, headers=headers, timeout=15)
        response.raise_for_status()
        data = response.json()

        if data.get("success") and data.get("data"):
            offers = data["data"]
            logger.info(f"Successfully fetched {len(offers)} {side} offers for {symbol}/{fiat} (page {page})")
            return offers
        else:
            logger.warning(f"API returned no data for {side} offers (page {page})")
            return []

    except requests.exceptions.RequestException as e:
        logger.error(f"Network error fetching {side} offers (page {page}): {e}")
        return []
    except ValueError as e:
        logger.error(f"JSON decode error for {side} offers (page {page}): {e}")
        return []
    except Exception as e:
        logger.error(f"Unexpected error fetching {side} offers (page {page}): {e}")
        return []

def fetch_all_offers(symbol: str = "USDT", fiat: str = "PEN", side: str = "BUY",
                     rows_per_page: int = 20, max_pages: int = 5,
                     page_delay: float = 1.0) -> List[Dict[str, Any]]:
    """
    Fetch all available offers for the given side by paginating.
    Reputation filtering has been removed to show all offers.
    """
    all_offers: List[Dict[str, Any]] = []
    consecutive_empty = 0

    logger.info(f"fetch_all_offers: {symbol}/{fiat} {side}, pages={max_pages}")

    min_delay = max(0.1, page_delay)

    for page in range(1, max_pages + 1):
        offers = fetch_offers(symbol, fiat, side, rows_per_page, page)

        if not offers:
            consecutive_empty += 1
            if consecutive_empty >= 2:
                logger.info(f"2 consecutive empty pages, stopping pagination for {symbol}/{fiat} {side}")
                break
            time.sleep(random.uniform(min_delay, min_delay + 1.0))
            continue
        else:
            consecutive_empty = 0

        all_offers.extend(offers)
        logger.debug(f"Page {page}: {len(offers)} offers (total: {len(all_offers)})")

        if page < max_pages:  # Don't delay after last page
            time.sleep(random.uniform(min_delay, min_delay + 1.0))

    logger.info(f"fetch_all_offers completed: {len(all_offers)} total offers for {symbol}/{fiat} {side}")
    return all_offers

def get_offer_link(offer_data: Dict[str, Any]) -> str:
    """
    Generate a valid link to Binance P2P offer.
    """
    try:
        # Extract advertiser information
        if isinstance(offer_data, dict):
            adv = offer_data.get("adv", offer_data)
            advertiser = offer_data.get("advertiser", adv.get("advertiser", {}))

            # Try to get advertiserNo first
            advertiser_no = (advertiser.get("advertiserNo") or
                            advertiser.get("userNo") or
                            advertiser.get("uid"))

            if advertiser_no:
                return f"{BINANCE_ADVERTISER_URL}{advertiser_no}"

            # Fallback to advNo if available
            adv_no = (adv.get("advNo") or
                     adv.get("advertNo") or
                     adv.get("adv_id"))

            if adv_no:
                return f"{BINANCE_ADVERTISER_URL}{adv_no}"

        # Generic market link as last resort
        return f"{BINANCE_MARKET_URL}/SELL/USDT?fiat=PEN"

    except Exception as e:
        logger.debug(f"get_offer_link error: {e}")
        return f"{BINANCE_MARKET_URL}/SELL/USDT?fiat=PEN"

def get_market_summary(symbol: str = "USDT", fiat: str = "PEN", **kwargs) -> Dict[str, Any]:
    """
    Get market summary for a specific trading pair.
    Reputation filtering has been removed to show all offers regardless of merchant reputation.
    """
    try:
        buy_offers = fetch_all_offers(symbol, fiat, "BUY", **kwargs)
        sell_offers = fetch_all_offers(symbol, fiat, "SELL", **kwargs)

        if not buy_offers or not sell_offers:
            return {}

        def get_adv(offer):
            return offer.get("adv", offer)

        # Find best offers
        best_buy_offer = min(buy_offers, key=lambda x: float(get_adv(x)["price"]))
        best_sell_offer = max(sell_offers, key=lambda x: float(get_adv(x)["price"]))

        best_buy_adv = get_adv(best_buy_offer)
        best_sell_adv = get_adv(best_sell_offer)

        buy_price = float(best_buy_adv["price"])
        sell_price = float(best_sell_adv["price"])
        spread = sell_price - buy_price
        spread_percentage = (spread / buy_price) * 100 if buy_price != 0 else 0.0

        # Calculate averages
        avg_buy_price = sum(float(get_adv(o)["price"]) for o in buy_offers) / len(buy_offers)
        avg_sell_price = sum(float(get_adv(o)["price"]) for o in sell_offers) / len(sell_offers)

        # Calculate market depth (total volumes)
        total_buy_volume = sum(float(get_adv(o).get("tradableQuantity", 0)) for o in buy_offers)
        total_sell_volume = sum(float(get_adv(o).get("tradableQuantity", 0)) for o in sell_offers)

        return {
            "symbol": symbol,
            "fiat": fiat,
            "best_buy_price": buy_price,
            "best_sell_price": sell_price,
            "spread": spread,
            "spread_percentage": spread_percentage,
            "avg_buy_price": avg_buy_price,
            "avg_sell_price": avg_sell_price,
            "total_buy_offers": len(buy_offers),
            "total_sell_offers": len(sell_offers),
            "total_buy_volume": total_buy_volume,
            "total_sell_volume": total_sell_volume,
            "best_buy_merchant": best_buy_adv.get("nickName", "Unknown"),
            "best_sell_merchant": best_sell_adv.get("nickName", "Unknown"),
            "best_buy_offer": best_buy_offer,
            "best_sell_offer": best_sell_offer,
            "best_buy_link": get_offer_link(best_buy_offer),
            "best_sell_link": get_offer_link(best_sell_offer),
            "all_buy_offers": buy_offers,
            "all_sell_offers": sell_offers
        }
    except Exception as e:
        logger.error(f"Error computing market summary for {symbol}/{fiat}: {e}")
        return {}

def validate_offer_data(offer: Dict[str, Any]) -> bool:
    """
    Validate if offer data contains required fields.
    """
    try:
        adv = offer.get("adv", {})
        required_fields = ["price", "advNo", "nickName", "minSingleTransAmount", "dynamicMaxSingleTransAmount"]
        return all(field in adv for field in required_fields)
    except Exception:
        return False

def get_supported_symbols() -> List[str]:
    """
    Get list of supported cryptocurrency symbols.
    """
    from config import SUPPORTED_SYMBOLS
    return SUPPORTED_SYMBOLS

def test_api_connection() -> bool:
    """
    Test if the Binance P2P API is accessible.
    """
    try:
        offers = fetch_offers("USDT", "PEN", "BUY", 1, 1)
        return len(offers) > 0
    except Exception:
        return False
