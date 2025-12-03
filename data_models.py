from pydantic import BaseModel, Field


class CompetitorIntel(BaseModel):
    """Model for the final, synthesized output of a single competitor."""
    competitor_name: str = Field(description="The formal name of the competitor.")
    service_type: str = Field(description="One of the four platform service types (e.g., 'AI-SPM').")
    core_capacity: str = Field(description="The primary function/capability identified.")
    key_features: list[str] = Field(description="A concise list of 3-5 key features.")
    source_url: str = Field(description="The source URL used for extraction.")
    latest_news_summary: str = Field(description="A concise, 1-2 sentence summary of the latest news retrieved.")
    latest_news_links: list[str] = Field(description="A list of 3 URLs for the top news articles.")






