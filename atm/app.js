const form=document.querySelector("#redeem"), result=document.querySelector("#result");
form.addEventListener("submit",async (event)=>{
  event.preventDefault();
  const button=form.querySelector("button");button.disabled=true;
  result.className="";result.textContent="Checking voucher...";
  try{
    const response=await fetch("/api/atm/redeem",{method:"POST",headers:{"Content-Type":"application/json","X-ATM-Key":document.querySelector("#key").value},body:JSON.stringify({code:document.querySelector("#voucher").value.trim()})});
    const data=await response.json();
    if(!response.ok)throw new Error(typeof data.detail==="string"?data.detail:"Invalid request");
    result.textContent="Virtual dispensing complete\nSimulated KHR: "+new Intl.NumberFormat("en-US").format(data.training_riel)+" ៛"+"\nReceipt: "+data.receipt;
    document.querySelector("#voucher").value="";
  }catch(e){result.className="error";result.textContent=e.message;}
  finally{button.disabled=false;}
});
