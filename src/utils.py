import functools
from logging import getLogger
from typing import cast

from lxml.html import HtmlElement
from requests.exceptions import HTTPError

logger = getLogger(__name__)


def find_by_xpath(tree: HtmlElement, xpath: str) -> list:
    result = tree.xpath(xpath)
    if not result:
        raise Exception(f"Fail to find data by xpath: {xpath}")
    return cast(list, result)


def response_handler(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            result = func(*args, **kwargs)
            return {"status": "ok", "data": result}
        except HTTPError as e:
            resp = e.response
            logger.exception("Ошибка HTTP %s: %s", resp.status_code, resp.text)
            return {"status": "error", "data": str(e)}
        except Exception as e:
            logger.exception("Что-то пошло нет так")
            return {"status": "error", "data": str(e)}

    return wrapper
