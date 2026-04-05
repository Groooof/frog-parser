import json
from logging import getLogger
from typing import Any, ClassVar, Self, cast

import requests
from furl import furl
from lxml import html
from lxml.html import HtmlElement
from tenacity import retry, stop_after_attempt, wait_exponential_jitter

from src.utils import find_by_xpath

logger = getLogger(__name__)


class BaseElement:
    name: ClassVar[str]

    def __init__(self) -> None:
        self._tree: HtmlElement | None = None

    @property
    def tree(self) -> HtmlElement | None:
        if self._tree is None:
            raise ValueError("HTML tree is not setted up yet!")
        return self._tree

    @tree.setter
    def tree(self, value: HtmlElement) -> None:
        self._tree = value

    def setup(self, tree: HtmlElement) -> "Self":
        self.tree = tree
        return self


class BasePage(BaseElement):
    url: ClassVar[str]

    def _load(self, params: dict | None = None, **kwargs: Any) -> "Self":
        params = params or {}
        url = furl(self.url.format(**kwargs))
        url.add(query_params=params)
        logger.info("Загружаем страницу %s (url: %s)", self.name, url)
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        tree = html.fromstring(resp.text)
        return self.setup(tree)

    def load(self, *args: Any, **kwargs: Any) -> "Self":
        return self._load(*args, **kwargs)


class CompanyElement(BaseElement):
    def get_name(self) -> str:
        xpath = "." + '//a[@data-test="company-name"]/h2/text()'
        return cast(str, find_by_xpath(self.tree, xpath)[0])

    def get_url(self) -> str:
        xpath = "." + '//a[@data-test="company-name"]/@href'
        return cast(str, find_by_xpath(self.tree, xpath)[0])


class CompaniesPage(BasePage):
    url = "https://www.wlw.de/en/search/page/{page}"
    name = "Список компаний"

    def __init__(self, countries: str, q: str):
        self._countries = countries
        self._q = q
        super().__init__()

    @retry(stop=stop_after_attempt(5), wait=wait_exponential_jitter(max=5, initial=1), reraise=True)
    def load(self, page: int = 1) -> "Self":
        params = {"countries": self._countries, "q": self._q}
        return super().load(params, page=page)

    def get_pages_count(self) -> int:
        xpath = '//div[@data-test="pagination"]/div[@data-test="pagination-number"]/text()'
        logger.info("Ищем кол-во страниц (xpath: %s)", xpath)
        data = find_by_xpath(self.tree, xpath)[0]
        if not data.isdecimal():
            raise Exception("Total pages count content is not integer")

        pages_count = int(data)
        logger.info("Найдено: %s", pages_count)
        return pages_count

    def get_companies_elements(self) -> list[CompanyElement]:
        xpath = '//div[@data-test="search-results"]//div[@data-test="company"]'
        data = find_by_xpath(self.tree, xpath)
        return [CompanyElement().setup(item) for item in data]

    def get_companies(self) -> list[dict]:
        xpath = '//script[@type="application/ld+json"]/text()'
        logger.info("Ищем список компаний (xpath: %s)", xpath)

        data = find_by_xpath(self.tree, xpath)[0]
        data_json = json.loads(data.strip())
        graph: list = data_json["@graph"]

        companies = None
        for item in graph:
            if item["@type"] == "ItemList":
                companies = item["itemListElement"]

        if companies is None:
            raise Exception("Companies JSON not found")

        logger.info("Найдено: %s...", str(companies)[:100])
        return cast(list[dict], companies)


class CompanyPage(BasePage):
    url = "https://www.wlw.de/en/company/{company_slug}"
    name = "Компания"

    @retry(stop=stop_after_attempt(5), wait=wait_exponential_jitter(max=5, initial=1), reraise=True)
    def load(self, company_slug: str) -> "Self":
        return super().load(company_slug=company_slug)

    def get_company_info(self) -> str:
        xpath = '//div[div/h2[contains(text(), "Company Information")]][contains(@class,"md:block")]'
        logger.info("Ищем информацию о компании (xpath: %s)", xpath)
        data = find_by_xpath(self.tree, xpath)[0]
        content = html.tostring(data, encoding="utf-8").decode(encoding="utf-8")
        return cast(str, content)


class ProductPage(BasePage):
    url = "https://www.wlw.de/en/company/{company_slug}/products/{product_slug}"
    name = "Продукт"

    @retry(stop=stop_after_attempt(5), wait=wait_exponential_jitter(max=5, initial=1), reraise=True)
    def load(self, company_slug: str, product_slug: str) -> "Self":
        return super().load(company_slug=company_slug, product_slug=product_slug)

    def get_name(self) -> str:
        xpath = "//div/div/div/div/div/h1/text()"
        logger.info("Ищем наименование продукта (xpath: %s)", xpath)

        data = find_by_xpath(self.tree, xpath)[0]
        return cast(str, data.strip())

    def get_logo_url(self) -> str:
        xpath = '//div[contains(@class, "@container/product-images")]/div/a/img/@src'
        logger.info("Ищем URL лого продукта (xpath: %s)", xpath)
        data = find_by_xpath(self.tree, xpath)[0]
        return cast(str, data.strip())

    def get_about(self) -> str:
        xpath = '//div[h2[contains(text(), "About")]]'
        logger.info("Ищем описание продукта (xpath: %s)", xpath)
        data = find_by_xpath(self.tree, xpath)[0]
        content = html.tostring(data, encoding="utf-8").decode(encoding="utf-8")
        return cast(str, content)
