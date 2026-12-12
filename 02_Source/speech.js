// No idle timer. Create the audio element only on the first explicit request.
function voicePlayer(lines) {
 let player=null,active=-1,next=0;
 function stop(){
   if(active<0)return;
   active=-1;
   player.pause();
 }
 function playOne(){
   if(active>=0||document.hidden)return;
   if(!player){
     player=new Audio();
     player.onended=()=>{active=-1};
   }
   active=next;
   player.src=lines[active].sound;
   player.play().then(()=>{next=(next+1)%lines.length}).catch(err=>{
     if(err.name!=='AbortError')stop();
   });
 }
 // Tie the mouth to audio playback, even after a delayed render frame.
 function sample(){
   if(active<0||player.paused||player.readyState<2)return null;
   const track=lines[active].lips;
   const f=Math.min(player.currentTime*60,track.length-1);
   const i=Math.floor(f),a=track[i],b=track[i+1]||a;
   const blend=c=>a[c]+(b[c]-a[c])*(f-i);
   const weight=Math.min(1,player.currentTime/.045,Math.max(0,(player.duration-player.currentTime)/.095));
   return {open:blend(0),round:blend(1),wide:blend(2),weight};
 }
 document.addEventListener('visibilitychange',stop);
 window.addEventListener('pagehide',stop);
 document.addEventListener('pointerdown',e=>{if(!e.target.closest('#b-voice'))stop()},true);
 document.addEventListener('keydown',e=>{if(!e.target.closest('#b-voice'))stop()},true);
 return {sample,playOne,stop,get text(){return active<0?'':lines[active].text}};
}
