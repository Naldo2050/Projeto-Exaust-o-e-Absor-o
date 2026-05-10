from dataclasses import dataclass


@dataclass(frozen=True)
class BestBook:
    bid_price: float
    bid_qty: float
    ask_price: float
    ask_qty: float


def calculate_ofi(prev: BestBook, curr: BestBook) -> float:
    """
    Calcula Order Flow Imbalance no melhor bid/ask.

    Positivo = pressão compradora.
    Negativo = pressão vendedora.
    """
    if curr.bid_price > prev.bid_price:
        bid_component = curr.bid_qty
    elif curr.bid_price == prev.bid_price:
        bid_component = curr.bid_qty - prev.bid_qty
    else:
        bid_component = -prev.bid_qty

    if curr.ask_price < prev.ask_price:
        ask_component = -curr.ask_qty
    elif curr.ask_price == prev.ask_price:
        ask_component = -(curr.ask_qty - prev.ask_qty)
    else:
        ask_component = prev.ask_qty

    return bid_component + ask_component


def normalize_ofi(ofi: float, prev: BestBook, curr: BestBook) -> float:
    """
    Normalize OFI by the average visible top-of-book size.

    The denominator is half the four quoted sizes, so practical values usually
    sit near [-2, +2]. Keep OFI_BIAS_THRESHOLD calibrated to this scale.
    """
    denominator = (
        prev.bid_qty +
        prev.ask_qty +
        curr.bid_qty +
        curr.ask_qty
    ) / 2
    if denominator <= 0:
        return 0.0
    return ofi / denominator
