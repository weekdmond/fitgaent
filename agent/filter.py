from typing import List, Dict, Any


def filter_items(items: List[Dict[str, Any]], max_price: float, min_volume: int = 500) -> List[Dict[str, Any]]:
    result = []
    for item in items:
        try:
            price = float(item.get("zk_final_price", 0) or 0)
            volume = int(item.get("volume", 0) or 0)
            commission_rate = float(item.get("commission_rate", 0) or 0)
        except (ValueError, TypeError):
            continue

        if volume < min_volume:
            continue
        if price > max_price:
            continue
        if commission_rate <= 0:
            continue

        result.append(item)
        if len(result) == 3:
            break

    return result
