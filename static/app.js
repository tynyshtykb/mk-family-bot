const $ = selector => document.querySelector(selector)
const main = $('main')
const statusLine = $('#status')
const input = $('#input')
const sid = sessionStorage.getItem('sid') || crypto.randomUUID()
sessionStorage.setItem('sid',sid)
const money = price => price.toLocaleString('ru') + ' ₸'
const isStaff = location.pathname === '/staff'
$(isStaff ? '#staff' : '#home').classList.add('active')
if (!['127.0.0.1','localhost'].includes(location.hostname)) {
  // По публичной ссылке панель и голос закрыты.
  for (const id of ['#staff','#mic','#upload']) $(id).hidden = true
  $('#mic').style.display = $('#upload').style.display = 'none'
}
function element(tag, text, className = '') {
  const el = document.createElement(tag)
  el.textContent = text
  el.className = className
  return el
}
function button(text, action) {
  const el = element('button', text)
  el.onclick = action
  return el
}
async function api(path, body) {
  const audio = body instanceof Blob
  const response = await fetch('/api/' + path, body ? {
    method:'POST', headers:{'X-Demo':'1','Content-Type':audio ? body.type : 'application/json'},
    body:audio ? body : JSON.stringify(body)
  } : {})
  if (!response.ok) throw Error('Ошибка сервера ' + response.status)
  return response.json()
}
let catalog
async function loadMenu() {
  catalog = await api('menu')
  $('time').textContent = catalog.time
  const filter = $('#filter')
  filter.length = 1
  for (const name of Object.keys(catalog.hours)) filter.add(new Option(name,name))
}
function listMenu() {
  const list = $('#list')
  list.replaceChildren()
  const filter = $('#filter').value
  const query = $('#search').value.trim().toLowerCase()
  const rows = catalog.menu.filter(r => (!filter || r.restaurant === filter) &&
    (r.name+' '+r.category+' '+r.restaurant).toLowerCase().includes(query))
  if (!rows.length) list.textContent = 'Ничего не нашли. Попробуйте другое название.'
  for (const r of rows) {
    const row = element('div','','row')
    const info = element('div',r.name + (r.portion ? ' · '+r.portion : ''))
    info.append(element('small',r.restaurant+' · '+r.spiciness + (catalog.open.includes(r.restaurant)?'':' · Сейчас закрыто')))
    const desc = r.composition || r.description
    if (desc) info.append(element('small',desc))
    row.append(info,button(money(r.price_kzt)+' ＋',()=>{
      $('dialog').close()
      const text = 'Заказать '+r.id
      if (isStaff) location.href = '/?item='+r.id
      else send(text,r.name)
    }))
    list.append(row)
  }
}
$('#menu').onclick = async () => {
  await loadMenu()
  listMenu()
  $('dialog').showModal()
}
$('#close').onclick = () => $('dialog').close()
$('#filter').onchange = $('#search').oninput = listMenu
let busy = false
function lock(value) {
  busy = value
  document.querySelectorAll('form button, #choices button, #reset, #menu').forEach(el=>el.disabled=value)
}
function showReply(data) {
  $('#welcome').hidden = true
  $('#thread').hidden = false
  const bubble = element('div',data.reply,'bubble')
  if (typeof data.photo === 'string' && data.photo.startsWith('https://static.tildacdn.pro/')) {
    const photo = document.createElement('img')
    photo.className = 'dish-photo'
    photo.alt = data.photo_name || 'Фото блюда'
    photo.title = photo.alt
    photo.referrerPolicy = 'no-referrer'
    photo.onerror = () => photo.remove()
    photo.src = data.photo
    bubble.append(photo)
  }
  if (typeof data.menu_url === 'string' && data.menu_url.startsWith('https://aktobefood.kz/')) {
    const link = element('a',data.kk ? 'Толық мәзір' : 'Полное меню','restaurant-link')
    link.href = data.menu_url
    link.target = '_blank'
    link.rel = 'noopener noreferrer'
    bubble.append(link)
  }
  $('#messages').append(bubble)
  for (const choice of data.choices || []) $('#choices').append(button(choice,()=>send(choice)))
}
async function send(text, label=text, event=crypto.randomUUID()) {
  if (busy || !text.trim()) return
  lock(true)
  $('#welcome').hidden = true
  $('#thread').hidden = false
  input.value = ''
  $('#choices').replaceChildren()
  if (label) $('#messages').append(element('div',label,'bubble mine'))
  statusLine.textContent = 'Подбираю ответ…'
  window.scrollTo(0,document.body.scrollHeight)
  try {
    const data = await api('chat',{sid,event,text})
    showReply(data)
    const {reply,choices,photo,photo_name,menu_url,kk} = data
    sessionStorage.setItem('lastReply',JSON.stringify({reply,choices,photo,photo_name,menu_url,kk}))
    statusLine.textContent = ''
  } catch {
    statusLine.textContent = 'Нет ответа от сервера.'
    $('#choices').append(button('Повторить',()=>send(text,'',event)))
  } finally {
    lock(false)
    window.scrollTo(0,document.body.scrollHeight)
  }
}
$('form').onsubmit = e => { e.preventDefault(); send(input.value.trim()) }
$('#reset').onclick = () => {
  sessionStorage.removeItem('sid')
  sessionStorage.removeItem('lastReply')
  location.assign('/')
}
document.querySelectorAll('#welcome button').forEach(el=>{
  el.onclick = ()=>send(el.dataset.send || el.textContent)
})
async function recognize(blob) {
  if (blob.size > 6*1024*1024) {
    statusLine.textContent = 'Выберите запись до 6 МБ'
    return
  }
  lock(true)
  statusLine.textContent = 'Распознаю речь на компьютере…'
  try {
    const data = await api('voice',blob)
    if (data.text) input.value = data.text.slice(0,500)
    statusLine.textContent = data.text ? 'Проверьте текст перед отправкой' : 'Речь не распознана'
    input.focus()
  } catch { statusLine.textContent = 'Не удалось прочитать аудио. Попробуйте короткую запись.' }
  finally { lock(false) }
}
$('#upload').onclick = ()=>$('#file').click()
$('#file').onchange = e=>{
  const file = e.target.files[0]
  if (file) recognize(file)
  e.target.value = ''
}
let recorder
$('#mic').onclick = async ()=>{
  if (recorder?.state === 'recording') return recorder.stop()
  let stream
  try {
    stream = await navigator.mediaDevices.getUserMedia({audio:true})
    const recording = new MediaRecorder(stream)
    recorder = recording
    const chunks = []
    recording.ondataavailable = e=>chunks.push(e.data)
    recording.onstop = ()=>{
      stream.getTracks().forEach(t=>t.stop())
      recognize(new Blob(chunks,{type:recording.mimeType}))
    }
    recording.start()
    lock(true)
    $('#mic').disabled = false
    statusLine.textContent = 'Идёт запись · Нажмите микрофон ещё раз для остановки'
    setTimeout(()=>{ if (recording.state==='recording') recording.stop() },45000)
  } catch {
    stream?.getTracks().forEach(t=>t.stop())
    statusLine.textContent = 'Микрофон недоступен. Кнопка + позволяет загрузить аудио.'
  }
}
async function dashboard() {
  const data = await api('staff')
  const tickets = element('section','')
  tickets.append(element('h2','Заказы и вопросы · '+data.tickets.length))
  if (!data.tickets.length) tickets.append(element('p','Здесь появятся подтверждённые заказы и вопросы гостей.'))
  for (const t of data.tickets) {
    const card = element('article','','ticket')
    const line = element('div','','bar')
    const select = element('select','')
    for (const value of ['Новый','В работе','Готово']) select.add(new Option(value,value,false,value===t.status))
    select.onchange = async ()=>{
      await api('staff/'+t.id,{status:select.value})
      await dashboard()
    }
    line.append(element('strong',t.kind+' №'+t.id),select)
    card.append(line,element('div',t.summary),element('small',t.created+' · '+t.channel))
    tickets.append(card)
  }
  const stats = element('aside','')
  for (const miss of [0,1]) {
    stats.append(element('h2',miss?'Не нашли':'Популярные запросы'))
    const queries = data.queries.filter(q=>q.miss===miss).slice(0,12)
    if (!queries.length) stats.append(element('p','Пока нет запросов'))
    for (const q of queries) {
      const row = element('div',q.term,'row')
      row.append(element('strong',q.count))
      stats.append(row)
    }
  }
  main.replaceChildren(tickets,stats)
}
loadMenu().then(()=>{
  const id = new URLSearchParams(location.search).get('item')
  const item = catalog.menu.find(r=>r.id===id)
  if (item && !isStaff) {
    history.replaceState(null,'','/')
    send('Заказать '+id,item.name)
  }
})
if (!isStaff && sessionStorage.getItem('lastReply')) showReply(JSON.parse(sessionStorage.getItem('lastReply')))
if (isStaff) {
  main.className = 'dashboard'
  dashboard()
  setInterval(()=>{ if (!main.contains(document.activeElement)) dashboard() },5000)
}

