import enum


class ReportStyle(enum.Enum):
    ACADEMIC = "academic"
    POPULAR_SCIENCE = "popular_science"
    NEWS = "news"
    SOCIAL_MEDIA = "social_media"
    PROJECT_PROPOSAL = "project_proposal"  # 立项报告
    MARKET_RESEARCH = "market_research"    # 市场调研报告
    PRODUCT_DEVELOPMENT = "product_development"  # 产品开发报告
