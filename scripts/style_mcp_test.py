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
    (ref/"analysis.json").write_text(json.dumps({"duration_s":4,"text": {
        "line_samples": [[t, y, .04, .3] for t in range(4) for y in (.65,.73)]},
        "transitions":{"list":[dict(t=1.8,type="whip_left",motion=dict(length=.28,speed=.15))]},
        "camera":{"travel_samples":[[(i+.5)/12,.02,0,0] for i in range(12)]}}))
    invocation = sys.argv[1:] or [sys.executable, "-m", "cuttoedit.server"]
    params = StdioServerParameters(command=invocation[0], args=invocation[1:],
                                   env={**os.environ, "CUTTOEDIT_HOME": str(home)})
    async with stdio_client(params) as (receive, send):
        async with ClientSession(receive, send) as client:
            await client.initialize()
            found = {t.name for t in (await client.list_tools()).tools}
            manifest = Path(__file__).resolve().parents[1]/"bundle"/"manifest.json"
            assert found == {t["name"] for t in json.loads(manifest.read_text(encoding="utf8"))["tools"]}
            assert {"auto_edit","review_auto_edit","approve_and_export"} <= found
            refused=await client.call_tool("approve_and_export",dict(project_id="example",storyboard_id="test",approved=False))
            assert refused.is_error and "approval" in refused.content[0].text

            async def call(tool, **args):
                result = await client.call_tool(tool, args)
                assert not result.is_error, str(result.content)[:240]
                return json.JSONDecoder().raw_decode(result.content[0].text)[0]

            assert (await call("extract_text_styles", ref_id=rid))["bands"][0]["samples"] == 4
            learned = await call("learn_style", name="roundtrip", ref_ids=[rid],lane_y=.65)
            pid = learned["profile_id"]
            assert (await call("get_learned_style", profile_id=pid))["target"]["y"] == .65
            assert (await call("list_learned_styles"))[0]["profile_id"] == pid
            two = await call("learn_style", name="stack", ref_ids=[rid],line_count=2)
            assert len(two["target"]["lines"]) == 2
            camera = await call("extract_motion_style",ref_id=rid)
            assert len(camera["steps"])==4
            motion = await call("learn_motion_style",name="push",ref_ids=[rid])
            assert motion["target"]["steps"]==camera["steps"]
            assert (await call("get_learned_style",profile_id=motion["profile_id"]))["kind"]=="motion"
            assert len(await call("list_learned_styles"))==3
            assert len((await call("list_caption_styles"))["styles"])>=22
            settings=(await call("extract_transition_styles",ref_id=rid))[0]["settings"]
            assert settings==dict(type="whip_left",dur=.14,strength=.5)
            saved=await call("learn_transition_style",name="left",ref_id=rid,index=0)
            assert saved["target"]["transition"]==settings
            print(f"{len(found)} tools, stdio learning and retrieval passed")


with TemporaryDirectory() as tmp:
    asyncio.run(run(Path(tmp)))
