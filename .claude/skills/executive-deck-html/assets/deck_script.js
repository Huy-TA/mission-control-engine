(function(){
var slides=Array.prototype.slice.call(document.querySelectorAll('section.slide'));
var stage=document.getElementById('stage');
var cur=0;
var q=parseInt(new URLSearchParams(location.search).get('slide'),10);
if(q>=1&&q<=slides.length){cur=q-1;}
function show(n){
  cur=Math.max(0,Math.min(slides.length-1,n));
  slides.forEach(function(s,k){s.classList.toggle('active',k===cur);});
  try{var u=new URL(location.href);u.searchParams.set('slide',cur+1);history.replaceState(null,'',u);}catch(e){}
}
function fit(){
  var s=Math.min(window.innerWidth/1280,window.innerHeight/720);
  stage.style.transform='translate(-50%,-50%) scale('+s+')';
}
document.addEventListener('keydown',function(e){
  var k=e.key;
  if(k==='ArrowRight'||k===' '||k==='Spacebar'||k==='PageDown'){e.preventDefault();show(cur+1);}
  else if(k==='ArrowLeft'||k==='PageUp'){e.preventDefault();show(cur-1);}
  else if(k==='f'||k==='F'){
    if(!document.fullscreenElement){document.documentElement.requestFullscreen&&document.documentElement.requestFullscreen();}
    else{document.exitFullscreen&&document.exitFullscreen();}
  }
});
document.addEventListener('click',function(e){
  if(e.clientX>window.innerWidth/2){show(cur+1);}else{show(cur-1);}
});
window.addEventListener('resize',fit);
fit();show(cur);
})();
