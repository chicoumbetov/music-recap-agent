"""B1 · Ваш локальный сервер. Запускается дочерним процессом через stdio."""
import sys
from mcp.server.fastmcp import FastMCP

from a_music import ChartQuery, chart
from kit import Hit, load


def server(profile: str) -> FastMCP:
    rows = load(profile)
    app = FastMCP('Side B Library', log_level='WARNING')
    # TODO B1 · см. SIDE_B.pdf, раздел B1
    raise NotImplementedError("B1")
    return app


if __name__ == '__main__':
    server(sys.argv[1]).run(transport='stdio')
