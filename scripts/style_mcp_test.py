"""Test the stdio tool catalog and round trip against a disposable project home."""
import asyncio
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def run(home):
    rid = "11223344"
    ref = home/"refs"/rid
    ref.mkdir(parents=True)
    (ref/"meta.json").write_text('{"stills":[]}')
    (ref/"analysis.json").write_text(json.dumps({"text": {
        "line_samples": [[t, .65, .04, .3] for t in range(4)]}}))
    invocation = sys.argv[1:] or [sys.executable, "-m", "cuttoedit.server"]
    params = StdioServerParameters(command=invocation[0], args=invocation[1:],
                                   env={**os.environ, "CUTTOEDIT_HOME": str(home)})
    async with stdio_client(params) as (receive, send):
        async with ClientSession(receive, send) as client:
            await client.initialize()
            found = {t.name for t in (await client.list_tools()).tools}
            manifest = Path(__file__).resolve().parents[1]/"bundle"/"manifest.json"
            assert found == {t["name"] for t in json.loads(manifest.read_text(encoding="utf8"))["tools"]}

            async def call(tool, **args):
                result = await client.call_tool(tool, args)
                assert not result.is_error, str(result.content)[:240]
                return json.JSONDecoder().raw_decode(result.content[0].text)[0]

            assert (await call("extract_text_styles", ref_id=rid))["bands"][0]["samples"] == 4
            learned = await call("learn_style", name="roundtrip", ref_ids=[rid])
            pid = learned["profile_id"]
            assert (await call("get_learned_style", profile_id=pid))["target"]["y"] == .65
            assert (await call("list_learned_styles"))[0]["profile_id"] == pid
            print(f"{len(found)} tools, stdio learning and retrieval passed")


with TemporaryDirectory() as tmp:
    asyncio.run(run(Path(tmp)))
