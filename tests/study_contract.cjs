// Exercise the checked-in migration with a real game event and an isolated PostgreSQL engine.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {execFileSync} = require("node:child_process");
const {randomUUID} = require("node:crypto");
const {PGlite} = require("@electric-sql/pglite");

async function verify() {
  const db = new PGlite();
  try {
    const root = path.resolve(__dirname, "..");
    const fixture = [
      "import json, uuid",
      "from shroud.campaign import load_level",
      "from shroud.game import Sandbox",
      "from shroud.level import Room",
      "from shroud.playtest import room_event",
      "w = Sandbox(room=Room(load_level('temple_01')), progress=(1, 3))",
      "w.reading.biome='grounds'",
      "def event(): return dict(room_event(w,uuid.uuid4().hex,'clear'),participant=uuid.uuid4().hex)",
      "new = event()",
      "w.reading.rules=14",
      "legacy=event()",
      "from shroud.campaign import CHAPTERS",
      "from shroud.journey import RoomReading",
      "journeys=[]",
      "for chapter,(_,layouts) in enumerate(CHAPTERS,1):",
      " for pos,layout in enumerate(layouts,1):",
      "  w=Sandbox(room=Room(load_level(layout)),progress=(pos,3),reading=RoomReading(layout,chapter=chapter,biome='grounds'))",
      "  w.reading.boss_kind=w.warden.boss if w.warden else 'none'",
      "  journeys.append(event())",
      "print(json.dumps([new,legacy,journeys]))",
    ].join("\n");
    const [room, old, journeys] = JSON.parse(execFileSync(process.argv[2] || "python3", ["-c",fixture],
      {cwd:root,env:{...process.env,PYGAME_HIDE_SUPPORT_PROMPT:"1"},encoding:"utf8"}).trim().split("\n").pop());
    const migration = fs.readFileSync(path.join(root,"backend","playtest.sql"),"utf8");
    await db.exec("create role anon; create role authenticated;");
    await db.exec(migration);
    await db.exec(migration);
    const send = event => db.query("select public.submit_shroud_room($1::jsonb)",[JSON.stringify(event)]);
    await db.exec("set role anon;");
    await db.exec("begin");
    for(const stage of journeys) await send(stage);
    await db.exec("rollback");
    await send(room);
    await send(room);
    await assert.rejects(send(old),{code:"22023"});
    const other = {...room,run_id:randomUUID(),participant:randomUUID()};
    await send(other);
    for (const bad of [{...room,chapter:1,layout:'final_02'},{...room,boss:'keeper'},{...room,consent:1},{...room,consent:2},{...room,room_no:"1"},
                      {...room,rules:17},{...room,rules:"18"},{...room,schema:1},{...room,metrics:{...room.metrics,mouse:2}},
                      {...room,stage:"death",attempt:2},{...room,metrics:{...room.metrics,objective:1}},{...room,boss:"unknown"},{...room,aim:"sample"},{...room,name:"unexpected"}, {...room,chapter:7}, {...room,played_on:"2001-01-01"},
                      {...room,metrics:{...room.metrics,throws:0,distant:1}}]) {
      await assert.rejects(send(bad),{code:"22023"});
    }
    for (const command of ["select * from public.shroud_suppression","select * from public.shroud_playtest", "delete from public.shroud_playtest",
                            "select * from public.shroud_upload_budget", "select public.prune_shroud_playtest()", "select public.erase_shroud_participant(gen_random_uuid())"]) {
      await assert.rejects(db.query(command),{code:"42501"});
    }
    await db.exec("reset role");
    assert.equal((await db.query("select count(*)::int as n from public.shroud_playtest")).rows[0].n,2);
    // Prime two adjacent minute buckets so a slow CI machine can cross a minute boundary.
    async function prime(bucket,value) {
      await db.query("insert into public.shroud_upload_budget select minute,$1,$2::int from generate_series(date_trunc('minute',now()),date_trunc('minute',now())+interval '1 minute',interval '1 minute') as s(minute) on conflict(minute,bucket) do update set accepted=excluded.accepted",[bucket,value]);
    }
    await prime((await db.query("select $1::uuid::text as id",[room.participant])).rows[0].id,29);
    await db.exec("set role anon");
    await send({...room,run_id:randomUUID()});
    await assert.rejects(send({...room,run_id:randomUUID()}),{code:"PT429"});
    await send(room);
    await db.exec("reset role");
    await prime("all",599);
    await db.exec("set role anon");
    await send({...room,participant:randomUUID()});
    await assert.rejects(send({...room,participant:randomUUID()}),{code:"PT429"});
    await db.exec("reset role");
    assert.equal((await db.query("select count(*)::int as n from public.shroud_playtest")).rows[0].n,4);
    await db.query("update public.shroud_playtest set received_at=now()-interval '91 days' where run_id=$1",[other.run_id]);
    await db.exec("select public.prune_shroud_playtest()");
    assert.equal((await db.query("select count(*)::int as n from public.shroud_playtest")).rows[0].n,3);
    await db.query("select public.erase_shroud_participant($1::uuid)",[room.participant]);
    assert.equal((await db.query("select count(*)::int as n from public.shroud_playtest")).rows[0].n,1);
    await db.exec("set role anon");
    await assert.rejects(send(room),{code:"22023"});
    await db.exec("reset role; set role authenticated");
    await assert.rejects(send(room),{code:"42501"});
    console.log("Synthetic study contract passed: migration, current consent only, roles, duplicates, quotas, pruning, erasure and delayed replay.");
  } finally {await db.close();}
}
verify().catch(error=>{console.error(error);process.exitCode=1;});
