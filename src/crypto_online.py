"""Consulta cotações atuais de criptomoedas pela API pública do CoinGecko."""

from dataclasses import dataclass
from collections.abc import Callable
from datetime import datetime
import json
import math
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

if __package__:
    from .retrieval import is_single_typo, normalize_text
else:
    from retrieval import is_single_typo, normalize_text

COINGECKO_API_URL = "https://api.coingecko.com/api/v3"
COINGECKO_PAGE_URL = "https://www.coingecko.com/"
EXCHANGE_RATE_API_URL = "https://open.er-api.com/v6/latest"
REQUEST_TIMEOUT_SECONDS = 15
CACHE_SECONDS = 60
FIAT_CACHE_SECONDS = 3600
CRYPTO_SEARCH_CACHE_SECONDS = 3600


class CryptoLookupError(RuntimeError):
    """Falha explícita ao consultar ou interpretar cotações de criptomoedas."""


@dataclass(frozen=True)
class CryptoAsset:
    coin_id: str
    name: str
    symbol: str
    aliases: tuple[str, ...]


@dataclass(frozen=True)
class CryptoQuery:
    assets: tuple[CryptoAsset, ...]
    currency: str
    top_market_cap: bool = False
    search_term: str | None = None
    amount: float = 1.0


@dataclass(frozen=True)
class FiatConversionQuery:
    base_currency: str
    target_currency: str
    amount: float


@dataclass(frozen=True)
class CryptoFromFiatQuery:
    fiat_currency: str
    asset: CryptoAsset | None
    search_term: str | None
    amount: float


CurrencyQuery = CryptoQuery | FiatConversionQuery | CryptoFromFiatQuery


ASSETS = (
    CryptoAsset("bitcoin", "Bitcoin", "BTC", ("bitcoin", "btc")),
    CryptoAsset("ethereum", "Ethereum", "ETH", ("ethereum", "ether", "eth")),
    CryptoAsset("tether", "Tether", "USDT", ("tether", "usdt")),
    CryptoAsset("usd-coin", "USD Coin", "USDC", ("usd coin", "usdc")),
    CryptoAsset("binancecoin", "BNB", "BNB", ("binance coin", "bnb")),
    CryptoAsset("solana", "Solana", "SOL", ("solana", "sol")),
    CryptoAsset("ripple", "XRP", "XRP", ("ripple", "xrp")),
    CryptoAsset("cardano", "Cardano", "ADA", ("cardano", "ada")),
    CryptoAsset("dogecoin", "Dogecoin", "DOGE", ("dogecoin", "doge")),
    CryptoAsset("tron", "TRON", "TRX", ("tron", "trx")),
    CryptoAsset("the-open-network", "Toncoin", "TON", ("toncoin", "ton")),
    CryptoAsset("litecoin", "Litecoin", "LTC", ("litecoin", "ltc")),
    CryptoAsset("bitcoin-cash", "Bitcoin Cash", "BCH", ("bitcoin cash", "bch")),
    CryptoAsset("polkadot", "Polkadot", "DOT", ("polkadot", "dot")),
    CryptoAsset("chainlink", "Chainlink", "LINK", ("chainlink", "link")),
    CryptoAsset("avalanche-2", "Avalanche", "AVAX", ("avalanche", "avax")),
    CryptoAsset("shiba-inu", "Shiba Inu", "SHIB", ("shiba inu", "shib")),
    CryptoAsset("stellar", "Stellar", "XLM", ("stellar", "xlm")),
    CryptoAsset("sui", "Sui", "SUI", ("sui",)),
    CryptoAsset("monero", "Monero", "XMR", ("monero", "xmr")),
)

_ASSET_ALIASES = sorted(
    (
        (normalize_text(alias), asset)
        for asset in ASSETS
        for alias in asset.aliases
    ),
    key=lambda item: len(item[0]),
    reverse=True,
)
_MARKET_TERMS = {
    "cotacao",
    "preco",
    "valor",
    "price",
    "vale",
    "valem",
    "worth",
    "quanto",
    "subiu",
    "caiu",
    "variacao",
    "top",
    "maior",
    "principais",
    "capitalizacao",
    "market cap",
    "marketcap",
}
_CRYPTO_TERMS = {
    "cripto",
    "criptoativo",
    "criptoativos",
    "criptomoeda",
    "criptomoedas",
    "moeda virtual",
    "moedas virtuais",
    "moeda digital",
    "moedas digitais",
    "token",
    "tokens",
    "coin",
    "coins",
    "digital",
}

_FIAT_CURRENCY_ALIASES = {
    "usd": ("usd", "dolar", "dolares", "dolar americano", "dolares americanos"),
    "brl": ("brl", "real", "reais", "real brasileiro", "reais brasileiros"),
    "eur": ("eur", "euro", "euros"),
    "gbp": ("gbp", "libra esterlina", "libras esterlinas", "libra britanica"),
    "jpy": ("jpy", "iene", "ienes", "yen", "yenes"),
    "cny": ("cny", "yuan", "renminbi"),
    "cad": ("cad", "dolar canadense", "dolares canadenses"),
    "aud": ("aud", "dolar australiano", "dolares australianos"),
    "chf": ("chf", "franco suico", "francos suicos"),
    "ars": ("ars", "peso argentino", "pesos argentinos"),
    "mxn": ("mxn", "peso mexicano", "pesos mexicanos"),
    "clp": ("clp", "peso chileno", "pesos chilenos"),
    "cop": ("cop", "peso colombiano", "pesos colombianos"),
    "inr": ("inr", "rupia indiana", "rupias indianas", "rupia", "rupias"),
    "krw": ("krw", "won sul coreano", "won"),
    "rub": ("rub", "rublo", "rublos"),
    "zar": ("zar", "rand sul africano", "rand"),
    "try": ("try", "lira turca", "liras turcas"),
    "nzd": ("nzd", "dolar neozelandes", "dolares neozelandeses"),
    "sgd": ("sgd", "dolar de singapura"),
    "hkd": ("hkd", "dolar de hong kong"),
    "sek": ("sek", "coroa sueca", "coroas suecas"),
    "nok": ("nok", "coroa norueguesa", "coroas norueguesas"),
    "dkk": ("dkk", "coroa dinamarquesa", "coroas dinamarquesas"),
    "pln": ("pln", "zloty", "zloti"),
    "thb": ("thb", "baht tailandes", "baht"),
    "aed": ("aed", "dirham dos emirados"),
    "rub": ("rub", "rublo russo", "rublos russos"),
    "idr": ("idr", "rupia indonesiana", "rupias indonesianas"),
    "php": ("php", "peso filipino", "pesos filipinos"),
    "pkr": ("pkr", "rupia paquistanesa", "rupias paquistanesas"),
    "ngn": ("ngn", "naira nigeriana", "nairas"),
    "ils": ("ils", "novo shekel israelense", "shekel israelense"),
    "czk": ("czk", "coroa tcheca", "coroas tchecas"),
    "huf": ("huf", "forint hungaro", "forints"),
    "ron": ("ron", "leu romeno", "leis romenos"),
    "isk": ("isk", "coroa islandesa", "coroas islandesas"),
    "bgn": ("bgn", "lev bulgaro", "leva bulgaros"),
    "all": ("lek albanes", "leke albaneses"),
}
_FIAT_ALIASES = sorted(
    (
        (normalize_text(alias), code)
        for code, aliases in _FIAT_CURRENCY_ALIASES.items()
        for alias in aliases
    ),
    key=lambda item: len(item[0]),
    reverse=True,
)
_COINGECKO_FIAT_CODES = {
    "aed", "ars", "aud", "brl", "cad", "chf", "clp", "cny", "czk",
    "dkk", "eur", "gbp", "hkd", "huf", "idr", "ils", "inr", "jpy",
    "krw", "mxn", "myr", "nok", "nzd", "php", "pkr", "pln", "rub",
    "sek", "sgd", "thb", "try", "usd", "zar",
}
_CURRENCY_QUERY_TERMS = {
    "converter", "conversao", "cambio", "taxa", "exchange", "convert",
    "converta", "conversor",
}
_QUERY_STOP_WORDS = {
    "a", "ao", "aos", "as", "com", "da", "das", "de", "do", "dos",
    "em", "entre", "e", "para", "por", "no", "na", "nos", "nas",
    "quanto", "qual", "quais", "cotacao", "preco", "valor", "vale",
    "valem", "subiu", "caiu", "variacao", "hoje", "agora", "atual",
    "atualmente", "principais", "maior", "maiores", "top", "market",
    "cap", "marketcap", "capitulo", "capitalizacao", "moeda", "moedas",
    "cripto", "criptoativo", "criptoativos", "criptomoeda",
    "criptomoedas", "virtual", "digitais", "digital", "token", "tokens",
    "coin", "coins", "todas", "todos", "all", "the", "of", "in", "to",
    "how", "much", "price", "worth", "rate", "exchange", "convert",
}
_AMOUNT_PATTERN = re.compile(
    r"(?<![\w])(\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)(?![\w])"
)


def currency_query_for_question(question: str) -> CurrencyQuery | None:
    normalized = normalize_text(question)
    assets = _matched_assets(normalized)
    fiat_mentions = _fiat_currency_mentions(question)
    candidate = _extract_crypto_search_term(normalized)
    amount = _requested_amount(question)
    has_market_term = _contains_any_term(normalized, _MARKET_TERMS)
    has_conversion_term = _contains_any_term(normalized, _CURRENCY_QUERY_TERMS)
    has_currency_pair = len(fiat_mentions) > 1
    has_crypto_to_fiat_pair = bool(assets and fiat_mentions)
    has_search_candidate = bool(candidate and fiat_mentions)
    has_amount_and_currency = bool(
        fiat_mentions and _AMOUNT_PATTERN.search(question)
    )
    if not (
        has_market_term
        or has_conversion_term
        or has_currency_pair
        or has_crypto_to_fiat_pair
        or has_search_candidate
        or has_amount_and_currency
    ):
        return None

    currency = _requested_quote_currency(fiat_mentions)
    if fiat_mentions and (assets or candidate):
        crypto_position = _first_asset_position(normalized)
        if crypto_position is None and candidate is not None:
            candidate_match = re.search(
                rf"(?<!\w){re.escape(candidate)}(?!\w)", normalized
            )
            crypto_position = (
                candidate_match.start() if candidate_match is not None else None
            )
        if crypto_position is not None and fiat_mentions[0][0] < crypto_position:
            return CryptoFromFiatQuery(
                fiat_currency=fiat_mentions[0][2],
                asset=assets[0] if assets else None,
                search_term=None if assets else candidate,
                amount=amount,
            )

    if assets:
        return CryptoQuery(tuple(assets), currency, amount=amount)

    crypto_context = _contains_any_term(normalized, _CRYPTO_TERMS)
    if candidate and (
        has_market_term
        or has_conversion_term
        or crypto_context
        or has_search_candidate
    ):
        return CryptoQuery(
            (),
            currency,
            search_term=candidate,
            amount=amount,
        )

    if crypto_context:
        return CryptoQuery((), currency, top_market_cap=True)

    if len(fiat_mentions) > 1:
        return FiatConversionQuery(
            fiat_mentions[0][2],
            fiat_mentions[1][2],
            amount,
        )
    if len(fiat_mentions) == 1:
        base_currency = fiat_mentions[0][2]
        target_currency = "usd" if base_currency == "brl" else "brl"
        return FiatConversionQuery(base_currency, target_currency, amount)
    return None


def crypto_query_for_question(question: str) -> CryptoQuery | None:
    query = currency_query_for_question(question)
    return query if isinstance(query, CryptoQuery) else None


def _matched_assets(normalized: str) -> list[CryptoAsset]:
    matches: list[tuple[int, CryptoAsset]] = []
    occupied: list[tuple[int, int]] = []
    for alias, asset in _ASSET_ALIASES:
        for match in re.finditer(rf"(?<!\w){re.escape(alias)}(?!\w)", normalized):
            if any(
                match.start() < end and start < match.end()
                for start, end in occupied
            ):
                continue
            occupied.append((match.start(), match.end()))
            matches.append((match.start(), asset))

    unique_assets = []
    seen_ids = set()
    for _, asset in sorted(matches, key=lambda match: match[0]):
        if asset.coin_id not in seen_ids:
            unique_assets.append(asset)
            seen_ids.add(asset.coin_id)
    return unique_assets


def _first_asset_position(normalized: str) -> int | None:
    positions = [
        match.start()
        for alias, _ in _ASSET_ALIASES
        for match in re.finditer(rf"(?<!\w){re.escape(alias)}(?!\w)", normalized)
    ]
    return min(positions) if positions else None


def _fiat_currency_mentions(
    question: str,
) -> list[tuple[int, int, str]]:
    normalized = normalize_text(question)
    matches: list[tuple[int, int, str]] = []
    occupied: list[tuple[int, int]] = []
    crypto_symbols = {asset.symbol.casefold() for asset in ASSETS}
    for alias, code in _FIAT_ALIASES:
        for match in re.finditer(rf"(?<!\w){re.escape(alias)}(?!\w)", normalized):
            if any(
                match.start() < end and start < match.end()
                for start, end in occupied
            ):
                continue
            occupied.append((match.start(), match.end()))
            matches.append((match.start(), match.end(), code))

    for symbol, code in (("R$", "brl"), ("€", "eur"), ("£", "gbp"),
                         ("₹", "inr"), ("¥", "jpy"), ("$", "usd")):
        start = 0
        while (symbol_match := question.find(symbol, start)) != -1:
            end = symbol_match + len(symbol)
            if not any(
                symbol_match < occupied_end and occupied_start < end
                for occupied_start, occupied_end in occupied
            ):
                occupied.append((symbol_match, end))
                matches.append((symbol_match, end, code))
            start = end

    for match in re.finditer(r"(?<![A-Z])([A-Z]{3})(?![A-Z])", question):
        code = match.group(1).lower()
        if code in crypto_symbols or any(
            match.start() < end and start < match.end()
            for start, end in occupied
        ):
            continue
        matches.append((match.start(), match.end(), code))

    return sorted(matches, key=lambda mention: mention[0])


def _requested_quote_currency(
    fiat_mentions: list[tuple[int, int, str]],
) -> str:
    return fiat_mentions[-1][2] if fiat_mentions else "brl"


def _requested_amount(question: str) -> float:
    match = _AMOUNT_PATTERN.search(question)
    if match is None:
        return 1.0
    raw_amount = match.group(1)
    if "," in raw_amount and "." in raw_amount:
        if raw_amount.rfind(",") > raw_amount.rfind("."):
            raw_amount = raw_amount.replace(".", "").replace(",", ".")
        else:
            raw_amount = raw_amount.replace(",", "")
    elif "," in raw_amount:
        groups = raw_amount.split(",")
        raw_amount = (
            "".join(groups)
            if len(groups) > 1 and len(groups[-1]) == 3
            else raw_amount.replace(",", ".")
        )
    try:
        amount = float(raw_amount)
    except ValueError:
        return 1.0
    return amount if math.isfinite(amount) and amount > 0 else 1.0


def _extract_crypto_search_term(normalized: str) -> str | None:
    ignored_words = set(_QUERY_STOP_WORDS)
    ignored_words.update(
        word for alias, _ in _FIAT_ALIASES for word in alias.split()
    )
    ignored_words.update(_FIAT_CURRENCY_ALIASES)
    candidate_words = [
        word for word in normalized.split()
        if word not in ignored_words and not word.isdigit()
    ]
    if not candidate_words or len(candidate_words) > 5:
        return None
    return " ".join(candidate_words)


def _contains_any_term(text: str, terms: set[str]) -> bool:
    words = set(text.split())
    return any(
        term in words if " " not in term else term in text
        for term in terms
    )


class CryptoClient:
    def __init__(self) -> None:
        self._cache: dict[tuple[str, ...], tuple[float, object]] = {}

    def answer(self, query: CurrencyQuery) -> str:
        if isinstance(query, FiatConversionQuery):
            return self._answer_fiat_conversion(query)
        if isinstance(query, CryptoFromFiatQuery):
            return self._answer_crypto_from_fiat(query)

        api_currency, conversion_rate, exchange_updated = (
            self._price_currency(query.currency)
        )
        if query.top_market_cap:
            result = self._cached_json(
                ("top", api_currency),
                lambda: self._request_json(
                    f"{COINGECKO_API_URL}/coins/markets",
                    {
                        "vs_currency": api_currency,
                        "order": "market_cap_desc",
                        "per_page": 5,
                        "page": 1,
                        "sparkline": "false",
                        "price_change_percentage": "24h",
                    },
                ),
            )
            answer_lines = self._format_market_list(
                result,
                api_currency,
                query.currency,
                conversion_rate,
            )
            heading = "Top 5 por capitalização de mercado"
        else:
            assets = query.assets
            if query.search_term:
                assets = (self._resolve_crypto_asset(query.search_term),)
            if not assets:
                raise CryptoLookupError(
                    "Informe o nome ou o ticker da criptomoeda para consultar."
                )
            ids = tuple(asset.coin_id for asset in assets)
            result = self._cached_json(
                ("price", api_currency, *ids),
                lambda: self._request_json(
                    f"{COINGECKO_API_URL}/simple/price",
                    {
                        "ids": ",".join(ids),
                        "vs_currencies": api_currency,
                        "include_24hr_change": "true",
                        "include_last_updated_at": "true",
                    },
                ),
            )
            answer_lines = self._format_prices(
                result,
                assets,
                api_currency,
                output_currency=query.currency,
                conversion_rate=conversion_rate,
                amount=query.amount,
            )
            heading = "Cotações atuais"

        conversion_note = ""
        if api_currency != query.currency:
            conversion_note = (
                f" Valores em {query.currency.upper()} convertidos de USD "
                f"pela taxa atual ({exchange_updated}); variação em 24h "
                "calculada em USD."
            )
        return (
            f"{heading} ({query.currency.upper()}):\n"
            + "\n".join(answer_lines)
            + f"\nFonte: CoinGecko ({COINGECKO_PAGE_URL})."
            + conversion_note
            + " "
            "Cotações oscilam e não são recomendação de investimento."
        )

    def _answer_fiat_conversion(self, query: FiatConversionQuery) -> str:
        rate, updated = self._exchange_rate(
            query.base_currency,
            query.target_currency,
        )
        converted_amount = query.amount * rate
        return (
            f"Câmbio indicativo:\n"
            f"{_format_money(query.amount, query.base_currency)} = "
            f"{_format_money(converted_amount, query.target_currency)}\n"
            f"Atualizado em {updated}. Fonte: ExchangeRate-API. "
            "A taxa pode variar entre provedores e instituições."
        )

    def _answer_crypto_from_fiat(self, query: CryptoFromFiatQuery) -> str:
        asset = query.asset
        if asset is None:
            if query.search_term is None:
                raise CryptoLookupError(
                    "Informe o nome ou o ticker da criptomoeda para converter."
                )
            asset = self._resolve_crypto_asset(query.search_term)

        result = self._cached_json(
            ("price", "usd", asset.coin_id),
            lambda: self._request_json(
                f"{COINGECKO_API_URL}/simple/price",
                {
                    "ids": asset.coin_id,
                    "vs_currencies": "usd",
                    "include_last_updated_at": "true",
                },
            ),
        )
        if not isinstance(result, dict) or not isinstance(
            result.get(asset.coin_id), dict
        ):
            raise CryptoLookupError(
                f"O CoinGecko não retornou uma cotação válida para {asset.name}."
            )
        price_usd = _finite_number(result[asset.coin_id].get("usd"))
        if price_usd is None or price_usd <= 0:
            raise CryptoLookupError(
                f"O CoinGecko não retornou um preço válido para {asset.name}."
            )

        if query.fiat_currency == "usd":
            fiat_to_usd = 1.0
            exchange_updated = "cotação em USD"
        else:
            fiat_to_usd, exchange_updated = self._exchange_rate(
                query.fiat_currency,
                "usd",
            )

        usd_amount = query.amount * fiat_to_usd
        crypto_amount = usd_amount / price_usd
        if not math.isfinite(crypto_amount):
            raise CryptoLookupError("A conversão calculada ficou fora do intervalo válido.")
        updated_at = result[asset.coin_id].get("last_updated_at")
        price_updated = ""
        if (
            isinstance(updated_at, (int, float))
            and math.isfinite(updated_at)
            and updated_at > 0
        ):
            price_updated = f"; preço atualizado em {_format_timestamp(updated_at)}"
        return (
            f"Conversão indicativa:\n"
            f"{_format_money(query.amount, query.fiat_currency)} ≈ "
            f"{_format_quantity(crypto_amount)} {asset.symbol.upper()} "
            f"({asset.name})\n"
            f"Preço consultado em USD: {_format_money(price_usd, 'usd')}; "
            f"câmbio: {exchange_updated}{price_updated}. "
            "Cotações oscilam e não são recomendação de investimento."
        )

    def _price_currency(self, target_currency: str) -> tuple[str, float, str]:
        if target_currency in _COINGECKO_FIAT_CODES:
            return target_currency, 1.0, ""
        rate, updated = self._exchange_rate("usd", target_currency)
        return "usd", rate, updated

    def _exchange_rate(self, base_currency: str, target_currency: str) -> tuple[float, str]:
        base_code = base_currency.upper()
        target_code = target_currency.upper()
        result = self._cached_json(
            ("fiat", base_code),
            lambda: self._request_exchange_rates(base_code),
            ttl_seconds=FIAT_CACHE_SECONDS,
        )
        if (
            not isinstance(result, dict)
            or result.get("result") != "success"
            or result.get("base_code") != base_code
            or not isinstance(result.get("rates"), dict)
        ):
            raise CryptoLookupError(
                "O provedor de câmbio retornou dados inválidos."
            )
        rate = _finite_number(result["rates"].get(target_code))
        if rate is None or rate <= 0:
            raise CryptoLookupError(
                f"O provedor não retornou uma taxa para {target_code}."
            )
        updated = result.get("time_last_update_utc")
        if not isinstance(updated, str):
            raise CryptoLookupError(
                "O provedor de câmbio não informou a data de atualização."
            )
        return rate, updated

    def _resolve_crypto_asset(self, search_term: str) -> CryptoAsset:
        result = self._cached_json(
            ("search", search_term.casefold()),
            lambda: self._request_json(
                f"{COINGECKO_API_URL}/search",
                {"query": search_term},
            ),
            ttl_seconds=CRYPTO_SEARCH_CACHE_SECONDS,
        )
        if not isinstance(result, dict) or not isinstance(result.get("coins"), list):
            raise CryptoLookupError(
                "A busca de criptomoedas retornou dados inválidos."
            )

        candidates = [
            item for item in result["coins"]
            if isinstance(item, dict)
            and isinstance(item.get("id"), str)
            and isinstance(item.get("name"), str)
            and isinstance(item.get("symbol"), str)
        ]
        normalized_term = normalize_text(search_term)
        exact_names = [
            item for item in candidates
            if normalize_text(item["name"]) == normalized_term
        ]
        exact_symbols = [
            item for item in candidates
            if item["symbol"].casefold() == normalized_term
        ]
        exact_matches = exact_names or exact_symbols
        if not exact_matches and len(normalized_term) >= 5:
            exact_matches = [
                item for item in candidates
                if is_single_typo(normalize_text(item["name"]), normalized_term)
            ]
        if not exact_matches:
            raise CryptoLookupError(
                f"Não encontrei uma criptomoeda com correspondência clara "
                f"para “{search_term}”. Tente o nome completo ou o ticker."
            )

        selected = min(
            exact_matches,
            key=lambda item: (
                _finite_number(item.get("market_cap_rank"))
                if _finite_number(item.get("market_cap_rank")) is not None
                else math.inf
            ),
        )
        return CryptoAsset(
            selected["id"],
            selected["name"],
            selected["symbol"].upper(),
            (search_term,),
        )

    def _cached_json(
        self,
        key: tuple[str, ...],
        fetch: Callable[[], object],
        ttl_seconds: int = CACHE_SECONDS,
    ) -> object:
        cached = self._cache.get(key)
        if cached is not None and time.monotonic() < cached[0]:
            return cached[1]
        result = fetch()
        self._cache[key] = (time.monotonic() + ttl_seconds, result)
        return result

    @staticmethod
    def _request_json(url: str, params: dict[str, object]) -> object:
        request = Request(
            f"{url}?{urlencode(params)}",
            headers={
                "Accept": "application/json",
                "User-Agent": "ImperiumAIPrototype/1.0",
            },
        )
        try:
            with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise CryptoLookupError(
                f"O CoinGecko respondeu com HTTP {exc.code}."
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise CryptoLookupError(
                "Não foi possível conectar ao CoinGecko."
            ) from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CryptoLookupError(
                "O CoinGecko retornou uma resposta inválida."
            ) from exc

    @staticmethod
    def _request_exchange_rates(base_currency: str) -> object:
        request = Request(
            f"{EXCHANGE_RATE_API_URL}/{base_currency}",
            headers={
                "Accept": "application/json",
                "User-Agent": "ImperiumAIPrototype/1.0",
            },
        )
        try:
            with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise CryptoLookupError(
                f"O provedor de câmbio respondeu com HTTP {exc.code}."
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise CryptoLookupError(
                "Não foi possível conectar ao provedor de câmbio."
            ) from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CryptoLookupError(
                "O provedor de câmbio retornou uma resposta inválida."
            ) from exc

    @staticmethod
    def _format_prices(
        result: object,
        assets: tuple[CryptoAsset, ...],
        currency: str,
        *,
        output_currency: str | None = None,
        conversion_rate: float = 1.0,
        amount: float = 1.0,
    ) -> list[str]:
        if not isinstance(result, dict):
            raise CryptoLookupError("A resposta do CoinGecko veio em formato inválido.")

        lines = []
        for asset in assets:
            values = result.get(asset.coin_id)
            if not isinstance(values, dict):
                raise CryptoLookupError(
                    f"A cotação de {asset.name} não veio na resposta."
                )
            price = _finite_number(values.get(currency))
            if price is None or price < 0:
                raise CryptoLookupError(
                    f"A cotação de {asset.name} veio em formato inválido."
                )
            change = _finite_number(values.get(f"{currency}_24h_change"))
            displayed_price = price * conversion_rate * amount
            display_currency = output_currency or currency
            asset_label = f"{asset.name} ({asset.symbol})"
            if amount != 1.0:
                asset_label = f"{amount:g} {asset.symbol} ({asset.name})"
            line = (
                f"{asset_label}: "
                f"{_format_money(displayed_price, display_currency)}"
            )
            if change is not None:
                line += f" ({change:+.2f}% em 24h)"
            updated_at = values.get("last_updated_at")
            if isinstance(updated_at, (int, float)) and updated_at > 0:
                line += f"; atualizado em {_format_timestamp(updated_at)}"
            lines.append(line)
        return lines

    @staticmethod
    def _format_market_list(
        result: object,
        currency: str,
        output_currency: str | None = None,
        conversion_rate: float = 1.0,
    ) -> list[str]:
        if not isinstance(result, list) or not result:
            raise CryptoLookupError(
                "O CoinGecko não retornou dados válidos para as principais moedas."
            )

        lines = []
        for position, item in enumerate(result, start=1):
            if not isinstance(item, dict):
                raise CryptoLookupError("Um item de cotação veio em formato inválido.")
            name = item.get("name")
            symbol = item.get("symbol")
            price = _finite_number(item.get("current_price"))
            if (
                not isinstance(name, str)
                or not isinstance(symbol, str)
                or price is None
                or price < 0
            ):
                raise CryptoLookupError(
                    "Os dados de uma moeda vieram incompletos ou inválidos."
                )
            line = (
                f"{position}. {name} ({symbol.upper()}): "
                f"{_format_money(price * conversion_rate, output_currency or currency)}"
            )
            change = _finite_number(item.get("price_change_percentage_24h"))
            if change is not None:
                line += f" ({change:+.2f}% em 24h)"
            updated_at = item.get("last_updated")
            if isinstance(updated_at, str):
                line += f"; atualizado em {_format_iso_timestamp(updated_at)}"
            lines.append(line)
        return lines


def _finite_number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _format_money(value: float, currency: str) -> str:
    if not math.isfinite(value):
        raise CryptoLookupError("O valor monetário calculado não é válido.")
    symbols = {
        "aed": "د.إ",
        "aud": "A$",
        "brl": "R$",
        "cad": "C$",
        "chf": "CHF",
        "cny": "CN¥",
        "eur": "€",
        "gbp": "£",
        "inr": "₹",
        "jpy": "¥",
        "usd": "US$",
    }
    if 0 < abs(value) < 0.0000000001:
        formatted = f"{value:.6g}".replace(".", ",")
    else:
        decimals = (
            min(12, 2 - math.floor(math.log10(abs(value))))
            if 0 < abs(value) < 0.01
            else 2
        )
        formatted = f"{value:,.{decimals}f}".replace(",", "X")
        formatted = formatted.replace(".", ",").replace("X", ".")
    symbol = symbols.get(currency.casefold())
    return f"{symbol} {formatted}" if symbol else f"{currency.upper()} {formatted}"


def _format_quantity(value: float) -> str:
    if not math.isfinite(value):
        raise CryptoLookupError("A quantidade de cripto calculada não é válida.")
    if value < 0.00000001:
        return f"{value:.8g}".replace(".", ",")
    formatted = f"{value:,.8f}".rstrip("0").rstrip(".")
    return formatted.replace(",", "X").replace(".", ",").replace("X", ".")


def _format_timestamp(timestamp: int | float) -> str:
    return datetime.fromtimestamp(timestamp).astimezone().strftime("%d-%m-%Y %H:%M")


def _format_iso_timestamp(timestamp: str) -> str:
    try:
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError as exc:
        raise CryptoLookupError(
            "O CoinGecko retornou uma data de atualização inválida."
        ) from exc
    return parsed.astimezone().strftime("%d-%m-%Y %H:%M")
