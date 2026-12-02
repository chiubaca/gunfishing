const fs=require('node:fs');
const validator=require(process.argv[2]);
(async()=>{
  for (const path of process.argv.slice(3)) {
    const result=await validator.validateBytes(new Uint8Array(fs.readFileSync(path)),{uri:path,maxIssues:0});
    fs.writeFileSync(`${__dirname}/${path.split('/').pop()}.spec.json`,JSON.stringify(result,null,2));
    const {numErrors,numWarnings,numInfos,numHints,messages}=result.issues;
    console.log(path,{numErrors,numWarnings,numInfos,numHints},messages.reduce((r,x)=>(r[x.code]=(r[x.code]||0)+1,r),{}));
    if(numErrors) process.exitCode=1;
  }
})().catch(e=>{console.error(e);process.exitCode=2;});
