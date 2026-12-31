"""Готовый второй MCP-сервер. Только loopback. Коды доступа учебные, не секреты."""
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.fastmcp import FastMCP
from pydantic import AnyHttpUrl

from kit import Signal, Year

URL = 'http://127.0.0.1:8765/mcp'


class DemoVerifier:
    async def verify_token(self, token: str) -> AccessToken | None:
        scopes = {'demo-duo': ['duet:read'], 'demo-muted': [], 'demo-empty': ['duet:read']}
        if token not in scopes:
            return None
        return AccessToken(token=token, client_id='side-b', subject=token.removeprefix('demo-'),
                           scopes=scopes[token], resource=URL)


radio = FastMCP('Radio 23:59', host='127.0.0.1', port=8765, stateless_http=True,
                json_response=True, token_verifier=DemoVerifier(),
                auth=AuthSettings(issuer_url=AnyHttpUrl('http://127.0.0.1:8765'),
                                  resource_server_url=AnyHttpUrl(URL), validate_token_resource=True,
                                  required_scopes=['duet:read']))


@radio.tool()
def signal(year: Year) -> Signal:
    """One deliberately shared, fictional listening interval. Never a full log."""
    user = get_access_token()
    if not user or user.subject == 'empty':
        raise ValueError('NO_SIGNAL')
    return Signal(track='s', at=f'{year}-12-31T18:59:11Z', seconds=44)


if __name__ == '__main__':
    radio.run(transport='streamable-http')
