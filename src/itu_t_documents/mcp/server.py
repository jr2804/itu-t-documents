"""The MCP server: its instructions, its tools and its entry point."""

from __future__ import annotations

from fastmcp import FastMCP

from itu_t_documents.mcp import catalogue, documents, download, meetings, publications, signals, sources, terminology

#: Instructions shown to the MCP client.
INSTRUCTIONS = """\
Access the documents of ITU-T study group meetings.

Documents are identified by study period, study group, meeting, document type
and number. The metadata of every meeting that was visited is kept in a local
SQLite database. A question about a study group or meeting that is already
stored is answered without contacting www.itu.int; only missing data is
synchronised first. Downloading a document needs TIES credentials.

The recommendations of the ITU-T and the ITU-R are read as well: they are
addressed as the ITU writes them (P.501, R-BT.500), their editions and the
patches that belong to them are listed, and the edition in force is
downloaded in the PDF in English unless another format or language is asked
for.

The test signals of the ITU-T are public: they are listed by signal, their
files are archives of up to several gigabytes, and a zip file or a tar ball
is unpacked when it is downloaded.

The terms and definitions of the ITU are public as well: they are searched in
the terminology application of the ITU, and the results of a search are kept
for a day.
"""

#: The MCP server instance.
mcp: FastMCP = FastMCP(
    name="itu-t-documents",
    instructions=INSTRUCTIONS,
)

mcp.tool(meetings.list_meetings)
mcp.tool(meetings.list_questions)
mcp.tool(documents.documents_for_question)
mcp.tool(documents.contributions_by_source)
mcp.tool(documents.search_documents)
mcp.tool(sources.top_sources)
mcp.tool(download.download_document)
mcp.tool(catalogue.list_periods)
mcp.tool(catalogue.list_study_groups)
mcp.tool(catalogue.list_structure)
mcp.tool(catalogue.search_structure)
mcp.tool(publications.recommendation_packages)
mcp.tool(publications.recommendation_component)
mcp.tool(publications.download_recommendation)
mcp.tool(publications.download_component)
mcp.tool(signals.test_signals)
mcp.tool(signals.test_signal_files)
mcp.tool(signals.download_test_signal)
mcp.tool(terminology.search_terms)


def main() -> None:
    """Run the MCP server over stdio."""
    mcp.run()
