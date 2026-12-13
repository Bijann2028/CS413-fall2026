const slides=[...document.querySelectorAll('.slide')];let current=0;
function show(index){current=Math.max(0,Math.min(slides.length-1,index));slides.forEach((slide,i)=>slide.classList.toggle('active',i===current));document.querySelector('#position').textContent=`${current+1} / ${slides.length}`;location.hash=String(current+1);}
document.querySelector('#previous').onclick=()=>show(current-1);
document.querySelector('#next').onclick=()=>show(current+1);
document.querySelector('#notes').onclick=()=>document.body.classList.toggle('show-notes');
document.addEventListener('keydown',event=>{if(['ArrowRight','PageDown',' '].includes(event.key)){event.preventDefault();show(current+1);}if(['ArrowLeft','PageUp'].includes(event.key)){event.preventDefault();show(current-1);}if(event.key.toLowerCase()==='n')document.body.classList.toggle('show-notes');});
show((Number(location.hash.slice(1))||1)-1);
