document.getElementById('change').addEventListener('click', ()=>{
  const el = document.getElementById('greeting')
  el.textContent = el.textContent === 'Hello, world!' ? 'Hello from Forecast v1!' : 'Hello, world!'
})
