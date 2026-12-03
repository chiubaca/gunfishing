const fs = require('node:fs');
const validator = require(process.argv[2]);
(async ()=>{for(const p of process.argv.slice(3)){
  const r=await validator.validateBytes(new Uint8Array(fs.readFileSync(p)),{uri:p,maxIssues:0});
  console.log(JSON.stringify(r));
}})().catch(e=>{console.error(e);process.exitCode=1;});
