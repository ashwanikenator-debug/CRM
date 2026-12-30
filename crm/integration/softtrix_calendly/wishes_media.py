"""Private user-provided video attachments for saved Wishes drafts only."""
from pathlib import Path
from werkzeug.utils import secure_filename
import frappe
from frappe.utils.file_manager import save_file,get_max_file_size
from softtrix_calendly import wishes
MIMES={'.mp4':'video/mp4','.mov':'video/quicktime','.webm':'video/webm'}

def limits():return dict(max_bytes=int(get_max_file_size()),extensions=list(MIMES),mime_types=list(MIMES.values()))
def validate_upload(filename,content,content_type,maximum):
    filename=secure_filename(filename or '')
    extension=Path(filename).suffix.lower()
    if extension not in MIMES:frappe.throw('Choose an MP4, MOV or WebM video.')
    if not content or len(content)>maximum:frappe.throw('Video exceeds the current upload limit or is empty.')
    if content_type and content_type not in (MIMES[extension],'application/octet-stream'):frappe.throw('Video file type does not match the filename.')
    if extension=='.webm':valid=content.startswith(b'\x1a\x45\xdf\xa3') and b'webm' in content[:4096].lower()
    else:valid=len(content)>=12 and content[4:8]==b'ftyp' and content[8:12] not in (b'avif',b'avis',b'heic',b'heix',b'mif1',b'M4A ',b'M4B ')
    if not valid:frappe.throw('The selected file is not a supported video container.')
    return filename,MIMES[extension]

def draft(campaign,permission='read'):
    wishes.admin();doc=frappe.get_doc(wishes.C,campaign);doc.check_permission(permission)
    if permission=='write' and doc.state!='Draft':frappe.throw('Only a Wishes draft can have its video changed.')
    return doc

def details(campaign):
    doc=draft(campaign)
    if not doc.get('video_file'):return None
    name=frappe.db.get_value('File',dict(file_url=doc.video_file,is_private=1,attached_to_doctype=wishes.C,attached_to_name=doc.name),'name')
    if not name:return None
    file=frappe.get_doc('File',name);file.check_permission('read')
    if not str(file.file_url).startswith('/private/files/'):return None
    return dict(name=file.name,filename=file.file_name,url=file.file_url,size=file.file_size,mime=MIMES.get(Path(file.file_name).suffix.lower(),''))

@frappe.whitelist(methods=['POST'])
def upload_video(campaign):
    doc=draft(campaign,'write')
    file=frappe.request.files.get('file')
    if not file:frappe.throw('Choose a video first.')
    content=file.stream.read(int(get_max_file_size())+1)
    filename,mime=validate_upload(file.filename,content,file.content_type,int(get_max_file_size()))
    saved=save_file(filename,content,wishes.C,doc.name,is_private=1,df='video_file')
    saved.check_permission('read')
    if not saved.is_private or saved.attached_to_doctype!=wishes.C or saved.attached_to_name!=doc.name:frappe.throw('The video could not be attached privately.')
    doc.video_file=saved.file_url;doc.save()
    return details(doc.name)

@frappe.whitelist(methods=['POST'])
def remove_video(campaign):
    doc=draft(campaign,'write');doc.video_file=None;doc.save()
    # Do not delete a File: it may still be owned/referenced elsewhere.
    return dict(removed=True,file_deleted=False)
