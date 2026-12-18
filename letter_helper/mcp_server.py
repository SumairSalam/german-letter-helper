"""MCP server with the letter tools. Run: python -m letter_helper.mcp_server"""

from datetime import datetime
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer
from pypdf import PdfReader

from letter_helper import facts, glossary

ROOT = Path(__file__).resolve().parent.parent
READ_FOLDERS = {"samples": ROOT / "samples", "inbox": ROOT / "inbox"}

mcp = MCPServer("german-letter-tools", log_level="WARNING")


@mcp.tool()
def read_letter(folder: str, file_name: str) -> dict[str, Any]:
    """Read a .txt or .pdf letter from the 'samples' or 'inbox' folder."""
    if folder not in READ_FOLDERS or Path(file_name).name != file_name:
        raise ValueError("Only files directly inside 'samples' or 'inbox' can be read.")
    path = READ_FOLDERS[folder] / file_name
    if path.suffix.lower() == ".pdf":
        text = "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    elif path.suffix.lower() == ".txt":
        text = path.read_text(encoding="utf-8-sig")
    else:
        raise ValueError("Only .txt and .pdf files are supported.")
    if not text.strip():
        raise ValueError("No text found. Scanned PDFs are not supported yet; paste the text instead.")
    return {"text": text}


@mcp.tool()
def extract_facts(text: str) -> dict[str, Any]:
    """Find dates, deadlines, amounts, IBANs, laws and reference numbers in a German letter."""
    return facts.extract(text)


@mcp.tool()
def explain_terms(text: str) -> dict[str, Any]:
    """Give simple English meanings for official German words found in the text."""
    return {"terms": glossary.find_terms(text)}


@mcp.tool()
def calculate_deadline(letter_date: str, number: int, unit: str) -> dict[str, Any]:
    """Cautious deadline from an ISO letter date. Unit: Monat, Woche, Werktag or Tag."""
    return {"date": facts.safe_deadline(letter_date, number, unit)}


@mcp.tool()
def save_draft(text: str) -> dict[str, Any]:
    """Save an approved reply in the 'drafts' folder. It never sends anything."""
    folder = ROOT / "drafts"
    folder.mkdir(exist_ok=True)
    path = folder / f"reply_{datetime.now():%Y-%m-%d_%H%M%S_%f}.txt"
    path.write_text(text, encoding="utf-8")
    return {"saved_to": f"drafts/{path.name}"}


if __name__ == "__main__":
    mcp.run()
