from pathlib import Path

path = Path('templates/bookings.html')
text = path.read_text()
start = text.find('const actionPopup=')
if start == -1:
    start = text.find('function placeActionMenu(details)')
end = text.find('refreshBookingStatuses();setInterval(refreshBookingStatuses,5000)', start)
if start == -1 or end == -1:
    raise SystemExit('action menu script block not found')
new = '''const actionPopup=document.createElement('div');actionPopup.className='action-popup-backdrop';actionPopup.setAttribute('hidden','');document.body.appendChild(actionPopup);let activeActionMenu=null;function closeActionPopup(){actionPopup.setAttribute('hidden','');actionPopup.innerHTML='';activeActionMenu=null;document.querySelectorAll('.action-menu[open]').forEach(function(menu){menu.removeAttribute('open')})}document.querySelectorAll('.action-menu').forEach(function(menu){const summary=menu.querySelector('summary');const panel=menu.querySelector('.action-menu-panel');if(!summary||!panel)return;summary.addEventListener('click',function(event){event.preventDefault();event.stopPropagation();if(activeActionMenu===menu){closeActionPopup();return}closeActionPopup();activeActionMenu=menu;const title=document.createElement('div');title.className='action-popup-title';title.textContent='Booking actions';const close=document.createElement('button');close.type='button';close.className='action-popup-close';close.setAttribute('aria-label','Close');close.textContent='×';close.addEventListener('click',closeActionPopup);const popupPanel=panel.cloneNode(true);popupPanel.classList.add('action-popup-panel');popupPanel.removeAttribute('style');actionPopup.appendChild(title);actionPopup.appendChild(close);actionPopup.appendChild(popupPanel);actionPopup.removeAttribute('hidden');});});actionPopup.addEventListener('click',function(event){if(event.target===actionPopup)closeActionPopup()});document.addEventListener('keydown',function(event){if(event.key==='Escape')closeActionPopup()});'''
path.write_text(text[:start] + new + text[end:])
