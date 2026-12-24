"""Enumerations shared by every part (values are stored in the database as strings)."""
from enum import Enum


class ProjectStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class SourceType(str, Enum):
    STATIC_PAGE = "static_page"      # plain HTML
    DYNAMIC_PAGE = "dynamic_page"    # JavaScript-rendered, needs a headless browser
    API = "api"                      # official JSON API (GET)
    RSS_FEED = "rss_feed"            # RSS / Atom
    FILE = "file"                    # CSV or Excel uploaded by a user


class TaskType(str, Enum):
    ACQUISITION = "acquisition"
    PROCESSING = "processing"
    ANALYSIS = "analysis"
    REPORT = "report"


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    PARTIAL = "partial"              # ran, but some values were missing
    FAILED = "failed"
    SKIPPED = "skipped"              # refused by the safety rules (SSRF, robots.txt)


class ExecutionStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIALLY_COMPLETED = "partially_completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RecordType(str, Enum):
    PRODUCT_OFFER = "product_offer"
    API_ITEM = "api_item"
    NEWS_ARTICLE = "news_article"


class AnalysisType(str, Enum):
    COMPETITOR_COMPARISON = "competitor_comparison"   # required in the MVP
    PRICE_MONITORING = "price_monitoring"             # changes since the previous execution
    SWOT = "swot"                                     # data-derived SWOT per competitor
    TREND_DETECTION = "trend_detection"               # keyword and share-of-voice trends in news
    PRICE_INDEX = "price_index"                       # price level of each competitor, country by country
    PROMOTIONS = "promotions"                         # announced or observed discounts
    ASSORTMENT = "assortment"                         # what others sell and a competitor does not
    SENTIMENT = "sentiment"                           # tone of news about each competitor (needs the AI)
    ANOMALIES = "anomalies"                           # values far from their own history
    FORECAST = "forecast"                             # short price forecast with its uncertainty
    BATTLECARDS = "battlecards"                       # one page per competitor, from the other analyses
    BRIEFING = "briefing"                             # what matters most in this run


class ReportFormat(str, Enum):
    PDF = "pdf"
    CSV = "csv"
