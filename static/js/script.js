const navToggle=document.querySelector(".nav-toggle");
const nav=document.querySelector(".nav");
const statusBox=document.getElementById("formStatus");
const form=document.getElementById("contactForm");
const glow=document.querySelector(".cursor-glow");

navToggle?.addEventListener("click",()=>nav.classList.toggle("open"));
document.querySelectorAll(".nav a").forEach(link=>link.addEventListener("click",()=>nav.classList.remove("open")));

document.addEventListener("mousemove",(e)=>{
  if(!glow)return;
  glow.style.left=`${e.clientX}px`;
  glow.style.top=`${e.clientY}px`;
});

const observer=new IntersectionObserver((entries)=>{
  entries.forEach(entry=>{if(entry.isIntersecting)entry.target.classList.add("visible")});
},{threshold:.12});
document.querySelectorAll(".reveal").forEach(el=>observer.observe(el));

const modalData = window.MODAL_DATA || {};
const modal=document.getElementById("infoModal");
const modalKicker=document.getElementById("modalKicker");
const modalTitle=document.getElementById("modalTitle");
const modalIntro=document.getElementById("modalIntro");
const modalATitle=document.getElementById("modalATitle");
const modalBTitle=document.getElementById("modalBTitle");
const modalListA=document.getElementById("modalListA");
const modalListB=document.getElementById("modalListB");
const modalExtra=document.getElementById("modalExtra");

function openModal(key){
  const data=modalData[key];
  if(!data||!modal)return;
  modalKicker.textContent=data.kicker || "";
  modalTitle.textContent=data.title || "";
  modalIntro.textContent=data.intro || "";
  modalATitle.textContent=data.aTitle || "Ce que nous faisons";
  modalBTitle.textContent=data.bTitle || "Ce que vous gagnez";
  modalListA.innerHTML=(data.a || []).map(item=>`<li>${item}</li>`).join("");
  modalListB.innerHTML=(data.b || []).map(item=>`<li>${item}</li>`).join("");
  modalExtra.innerHTML=data.extra || "";
  modal.classList.add("open");
  modal.setAttribute("aria-hidden","false");
  document.body.classList.add("modal-open");
}
function closeModal(){
  if(!modal)return;
  modal.classList.remove("open");
  modal.setAttribute("aria-hidden","true");
  document.body.classList.remove("modal-open");
}
document.querySelectorAll("[data-modal]").forEach(card=>{
  card.addEventListener("click",()=>openModal(card.dataset.modal));
});
document.querySelectorAll("[data-close-modal]").forEach(el=>el.addEventListener("click",closeModal));
document.addEventListener("keydown",(e)=>{if(e.key==="Escape")closeModal()});

const counters = document.querySelectorAll(".counter");
const counterObserver = new IntersectionObserver((entries, obs) => {
  entries.forEach(entry => {
    if (!entry.isIntersecting) return;
    const el = entry.target;
    const target = Number(el.dataset.target || 0);
    const duration = 1300;
    const start = performance.now();

    function tick(now){
      const progress = Math.min((now - start) / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      el.textContent = Math.round(target * eased);
      if(progress < 1) requestAnimationFrame(tick);
    }

    requestAnimationFrame(tick);
    obs.unobserve(el);
  });
}, {threshold:.45});
counters.forEach(counter => counterObserver.observe(counter));

form?.addEventListener("submit",async(e)=>{
  e.preventDefault();
  statusBox.textContent="Envoi en cours...";
  statusBox.style.color="#dbe8f7";
  const data=Object.fromEntries(new FormData(form).entries());
  try{
    const response=await fetch("/contact",{
      method:"POST",
      headers:{"Content-Type":"application/json"},
      body:JSON.stringify(data)
    });

    const raw=await response.text();
    let result;
    try{
      result=JSON.parse(raw);
    }catch(parseError){
      console.error("Réponse non JSON reçue par /contact:", raw);
      throw new Error(`Render renvoie une page HTML au lieu du JSON (${response.status}). Vérifie que c'est bien un Web Service Flask et regarde les logs Render.`);
    }

    if(!response.ok||!result.success)throw new Error(result.message||"Erreur pendant l'envoi.");
    statusBox.textContent=result.message;
    statusBox.style.color="#62f0b5";
    form.reset();
  }catch(error){
    statusBox.textContent=error.message;
    statusBox.style.color="#ff9a9a";
  }
});
