import re

from . import _contract as contract


def check_library_text(field, value):
    if isinstance(value, list):
        for index, part in enumerate(value):
            check_library_text(f"{field}[{index}]", part)
    elif re.search(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002FA1F\U00030000-\U000323AF]", value):
        raise ValueError(contract.text("library", "language", field=field))
