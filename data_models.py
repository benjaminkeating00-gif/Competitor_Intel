from pydantic import BaseModel, Field


class PageScrapeResult(BaseModel):
    ok: bool
    text: str
    source_url: str
    reason: str


class NewsArticle(BaseModel):
    """Model for a single news article."""
    url: str = Field(description="The article URL")
    title: str = Field(description="The article title")
    date: str | None = Field(default=None, description="Publish date in YYYY-MM-DD format, or None if not found")
    rank: int = Field(description="Ranking by recency/position (1=most recent)")


class CompetitorNewsResult(BaseModel):
    """Model for news scraping results for a single competitor."""
    name: str = Field(description="Competitor name")
    url: str = Field(description="The news/blog source URL")
    articles: list[NewsArticle] = Field(description="List of selected news articles (max 3)")
    error: str | None = Field(default=None, description="Error message if scraping failed, None if successful")
    validation_passed: bool | None = Field(default=None, description="Whether known article validation passed (None if no validation configured)")


class CompetitorIntel(BaseModel):
    """Model for the final, synthesized output of a single competitor."""
    competitor_name: str = Field(description="The formal name of the competitor.")
    service_type: str = Field(description="One of the four platform service types (e.g., 'AI-SPM').")
    core_capacity: str = Field(description="The primary function/capability identified.")
    key_features: list[str] = Field(description="A concise list of 3-5 key features.")
    source_url: str = Field(description="The source URL used for extraction.")
    latest_news_summary: str = Field(description="A concise, 1-2 sentence summary of the latest news retrieved.")
    latest_news_links: list[str] = Field(description="A list of 3 URLs for the top news articles.")






