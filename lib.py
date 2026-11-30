import re

from pathlib import Path

FOLDER = Path(__file__).parent / "prompts"


# --------- LOAD: READ PROMPTS FROM FILES ---------
def load(name: str, version: int) -> str:
    """Reads prompts/{name}.v{version}.txt"""
    path = FOLDER / f"{name}.v{version}.txt"

    if not path.is_file():
        raise FileNotFoundError(f"Couldn't find prompt: {name} v{version}")

    return path.read_text(encoding="utf-8")


# -------- FILL TEMPLATE PROMPT FILE ---------
def fill(template: str, **values) -> str:
    """Fills {values} in prompt files"""
    required = set(re.findall(r"\{(\w+)}", template))
    missing = required - values.keys()

    if missing:
        raise ValueError(f"Missing variables: {sorted(missing)}")

    return template.format(**values)


# -------- BREAK THE CLOSING TAG --------
def break_closing_tag(text: str, tag: str) -> str:
    """Breaks the </tag> format in user text"""
    # Users can inject their instructions by closing the systems instructions
    # So replace </tag> with </tag_> then it becomes a normal text instead of a closing tag
    return re.sub(rf"</\s*{tag}\s*>", f"</{tag}_>", text, flags=re.I)
