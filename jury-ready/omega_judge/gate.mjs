import fs from 'node:fs'
import {createHash,randomUUID} from 'node:crypto'
import {execFileSync} from 'node:child_process'
import assert from 'node:assert/strict'
import {DurableRunController,FileDurableRunStore,FileOmegaDurableTaskJournalStore,runOmegaDurableTaskEpoch} from '@future-agi/omega-core'

process.env.OMEGA_STORE_ENCRYPTION='off'
process.umask(0o077)
const [mode,dir,file,source='live',stop='0']=process.argv.slice(2)
assert(['start','resume','pause'].includes(mode))
const path=n=>dir+'/'+n, read=n=>fs.readFileSync(n,'utf8')
const digest=x=>createHash('sha256').update(x).digest('hex')
const storePath=path('runs.json'), jp=path('journal.json')
const store=new FileDurableRunStore(storePath)
const log=o=>console.log(JSON.stringify({pid:process.pid,at:new Date(),...o}))
let id,claims,binding
const runtime={journalDisabled:true,async run(agent,input){
  assert.equal(input.input,binding)
  const journal=new FileOmegaDurableTaskJournalStore(jp)
  const steps=claims.map((claim,i)=>({
    stepId:'claim-'+i,stepKind:'activity',input:{claim,binding},
    async handler({idempotencyKey}){
      log({call:i,idempotencyKey})
      const result=JSON.parse(execFileSync('python3',['-IB','verify.py',source],{input:JSON.stringify(claim),timeout:30000}))
      if(i+1===Number(stop)) log({requested:(await controller.pause(id,'judge midpoint')).status})
      return {result:{...result,id:i}}
    }
  }))
  const receipt=await runOmegaDurableTaskEpoch({taskId:id,epochId:'review',steps,journal})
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
  const raw=read(file)
  claims=JSON.parse(raw)
  assert(Array.isArray(claims)&&claims.length>=2&&claims.length<=12)
  assert(claims.every(c=>Object.keys(c).sort().join()==='claimed,metric,repo'))
  binding=digest(raw+'\n'+(source==='live'?'live':digest(read(source))))
  const seal=()=>JSON.stringify({id,binding,store:digest(read(storePath)),journal:digest(read(jp))})
  let run
  if(mode==='start'){
    assert(Number.isInteger(+stop)&&+stop>=0&&+stop<claims.length)
    const q=await controller.submit({id:'evidence',name:'EvidenceGate',instructions:'Verify public claims'},{input:binding})
    id=q.id
    fs.writeFileSync(path('id'),id)
    log({id,binding})
    run=await controller.dispatch(id)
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
