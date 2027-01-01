"""B1 · Ваш локальный сервер. Запускается дочерним процессом через stdio."""
import sys
from mcp.server.fastmcp import FastMCP

from a_music import ChartQuery, chart
from kit import Hit, load


def server(profile: str) -> FastMCP:
    rows = load(profile)
    app = FastMCP('Side B Library', log_level='WARNING')

    @app.tool()
    def top_track(query: ChartQuery) -> Hit:
        """Посчитать лидера года по журналу слушателя; query: год 2026 и опциональный exclude_day."""
        return chart(rows, query)

    return app


if __name__ == '__main__':
    server(sys.argv[1]).run(transport='stdio')
