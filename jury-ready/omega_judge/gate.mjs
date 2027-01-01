import fs from 'node:fs'
import {createHash,randomUUID} from 'node:crypto'
import {execFileSync} from 'node:child_process'
import assert from 'node:assert/strict'
import {DurableRunController,FileDurableRunStore,FileOmegaDurableTaskJournalStore,runOmegaDurableTaskEpoch} from '@future-agi/omega-core'

process.env.OMEGA_STORE_ENCRYPTION='off'
process.umask(0o077)
const [mode,dir,file,source='live',stop='0']=process.argv.slice(2)
assert(['start','resume','pause','recover'].includes(mode))
const path=n=>dir+'/'+n, read=n=>fs.readFileSync(n,'utf8')
const digest=x=>createHash('sha256').update(x).digest('hex')
const storePath=path('runs.json'), jp=path('journal.json')
const store=new FileDurableRunStore(storePath)
const log=o=>console.log(JSON.stringify({pid:process.pid,at:new Date(),...o}))
let id,claims,binding,sourceHash,lock
const lease=32000 // longer than bounded 30s read. Never force takeover.
const hashFile=f=>digest(fs.readFileSync(f))
function atomic(name,value,once=false){
  const tmp=path('.'+randomUUID())
  fs.writeFileSync(tmp,value,{flag:'wx',mode:0o400,flush:true})
  if(once){fs.linkSync(tmp,path(name));fs.unlinkSync(tmp)}
  else fs.renameSync(tmp,path(name))
  fs.fsyncSync(lock)
}
function checkSource(){
  if(source!=='live')assert.equal(hashFile(source),sourceHash,'changed source')
}
function checkFresh(){
  if(source==='live')return // each pending live handler performs fresh reads
  for(const e of Object.values(JSON.parse(read(source)))){
    const age=Date.now()-Date.parse(e.retrieved_at)
    assert(age>=0&&age<60000,'expired or invalid frozen source')
  }
}
function validatePrefix(i){
  const rows=read(jp).trim().split('\n').map(x=>JSON.parse(x))
  let cursor=0
  for(const r of rows){
    assert(r.taskId===id&&r.epochId==='review'&&r.stepId==='claim-'+cursor&&cursor<=i)
    assert.deepEqual(r.input,{claim:claims[cursor],binding})
    if(r.status==='started')continue
    assert(r.status==='succeeded'&&cursor<i)
    const v=r.result
    assert.equal(v.id,cursor)
    for(const k of ['repo','metric','claimed'])assert.deepEqual(v[k],claims[cursor][k])
    assert(['VERIFIED','CONTRADICTED','UNKNOWN'].includes(v.status))
    assert.equal(read(path('result-'+cursor)),digest(JSON.stringify(v)),'unbound result')
    cursor++
  }
  assert(cursor===i&&rows.at(-1).status==='started')
  return rows.at(-1).metadata.claim
}
const stamp=()=>JSON.stringify({id,binding,store:hashFile(storePath),journal:hashFile(jp)})
const runtime={journalDisabled:true,async run(agent,input){
  assert.equal(input.input,binding)
  const journal=new FileOmegaDurableTaskJournalStore(jp)
  const steps=claims.map((claim,i)=>({
    stepId:'claim-'+i,stepKind:'activity',input:{claim,binding},
    async handler({idempotencyKey}){
      checkSource()
      if(mode==='recover')checkFresh()
      validatePrefix(i)
      atomic('boundary',JSON.stringify({i,pid:process.pid,stamp:stamp()}))
      log({call:i,idempotencyKey})
      const result=JSON.parse(execFileSync('python3',['-IB','verify.py',source],{input:JSON.stringify(claim),timeout:30000}))
      if(i+1===Number(stop)) log({requested:(await controller.pause(id,'judge midpoint')).status})
      checkSource()
      const row={...result,id:i}
      atomic('result-'+i,digest(JSON.stringify(row)),true)
      return {result:row}
    }
  }))
  const receipt=await runOmegaDurableTaskEpoch({taskId:id,epochId:'review',steps,journal,claimLeaseMs:lease})
  log({receipt})
  assert.equal(receipt.steps.length,claims.length)
  assert(receipt.steps.every(s=>s.status==='succeeded'))
  return {id:randomUUID(),agentId:agent.id,traceId:input.traceId||randomUUID(),sessionId:input.sessionId,
    content:JSON.stringify(receipt.steps.map(s=>s.result)),messages:[],toolResults:[],learningItems:[],memoriesWritten:[]}
}}
const controller=new DurableRunController({runtime,store})
async function main(){
  if(mode==='start') fs.mkdirSync(dir,{mode:0o700})
  else id=read(path('id'))
  if(mode==='pause'){
    log({requested:(await controller.pause(id,'manual')).status})
    return
  }
  // util-linux flock operates on the inherited directory open file description.
  lock=fs.openSync(dir,'r')
  try{execFileSync('/usr/bin/flock',['-n','3'],{stdio:['ignore','ignore','ignore',lock]})}
  catch{throw Error('worker busy or locking unavailable')}
  const raw=read(file)
  claims=JSON.parse(raw)
  assert(Array.isArray(claims)&&claims.length>=2&&claims.length<=12)
  assert(claims.every(c=>Object.keys(c).sort().join()==='claimed,metric,repo'))
  sourceHash=source==='live'?null:hashFile(source)
  const contract={version:1,folder:fs.realpathSync(dir),claims:hashFile(file),sourceHash,
    code:['gate.mjs','verify.py','package-lock.json',...['agent','evidence_policy','receipt_binding','offline_sdk'].map(x=>'../bound_judge/'+x+'.py')].map(hashFile)}
  binding=digest(JSON.stringify(contract))
  const identity=()=>JSON.stringify({id,binding,contract})
  if(mode!=='start')assert.equal(read(path('identity')),identity(),'job binding mismatch')
  const seal=stamp
  let run
  if(mode==='start'){
    assert(Number.isInteger(+stop)&&+stop>=0&&+stop<claims.length)
    const q=await controller.submit({id:'evidence',name:'EvidenceGate',instructions:'Verify public claims'},{input:binding})
    id=q.id
    atomic('id',id,true)
    atomic('identity',identity(),true)
    log({id,binding})
    run=await controller.dispatch(id)
  }else if(mode==='recover'){
    const checkpoint=JSON.parse(read(path('boundary')))
    assert.equal(checkpoint.stamp,stamp(),'unsealed checkpoint')
    const current=await store.get(id)
    assert(current?.status==='running'&&current.input.input===binding)
    assert.equal((await store.list()).length,1)
    const active=validatePrefix(checkpoint.i)
    assert(active.leaseMs===lease&&Date.now()-Date.parse(active.at)>lease,'activity lease live')
    assert(Date.now()-Date.parse(current.updatedAt)>lease,'run not stale')
    assert(Number.isSafeInteger(checkpoint.pid)&&checkpoint.pid>0)
    try{process.kill(checkpoint.pid,0);throw Error('worker alive')}
    catch(e){if(e.code!=='ESRCH')throw e}
    checkFresh()
    run=await controller.dispatchNext({recoverStaleAfterMs:lease})
    assert(run?.id===id,'native recovery refused')
  }else{
    assert.equal(read(path('seal')),seal(),'checkpoint or input mismatch')
    assert.equal((await store.get(id))?.status,'paused')
    run=await controller.resume(id)
  }
  log({id,status:run.status,error:run.error,checkpoints:run.checkpoints.map(c=>c.status)})
  if(run.status==='paused') fs.writeFileSync(path('seal'),seal())
  else {
    assert.equal(run.status,'succeeded')
    fs.writeFileSync(path('result.json'),run.output.content,{flag:'wx'})
    console.log(run.output.content)
  }
}
main().catch(e=>{console.error('NO RESULT',e.message);process.exitCode=1})
