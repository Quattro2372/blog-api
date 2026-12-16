from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Password = Annotated[SecretStr, Field(min_length=8, max_length=128)]
Status = Literal["draft", "published"]
# Идентификаторы должны помещаться в целое число SQLite.
Identifier = Annotated[int, Field(gt=0, le=2**63 - 1)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Output(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Login(Input):
    login: Annotated[
        str,
        StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[a-zA-Z0-9_]{3,40}$"),
    ]
    password: Password


class Register(Login):
    first_name: Name
    last_name: Name


class PasswordChange(Input):
    old_password: Password
    new_password: Password


class Refresh(Input):
    refresh_token: str = Field(min_length=1, max_length=128)


class Tokens(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class Author(Output):
    id: int
    first_name: str
    last_name: str


class Profile(Author):
    login: str


class CategoryOut(Output):
    id: int
    name: str


class ArticleIn(Input):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=180)]
    content: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50000)
    ]
    category_id: Identifier
    status: Status = "draft"


class ArticleInfo(Output):
    id: int
    title: str
    published_at: datetime | None
    category: CategoryOut
    author: Author
    status: Status
    sentiment: Literal["positive", "negative", "neutral"]
    age_rating: Literal["0+", "6+", "12+", "16+", "18+"]
    created_at: datetime
    updated_at: datetime
    views: int
    likes_count: int
    comments_count: int
    liked: bool = False


class ArticlePreview(ArticleInfo):
    excerpt: str


class ArticleOut(ArticleInfo):
    content: str


class CommentBody(Input):
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class CommentIn(CommentBody):
    article_id: Identifier


class Moderation(Input):
    hidden: bool


class CommentOut(Output):
    id: int
    article_id: int
    author: Author
    content: str
    hidden: bool
    created_at: datetime


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    size: int


class Pagination(BaseModel):
    page: int
    size: int
