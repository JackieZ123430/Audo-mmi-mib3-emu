"""Certificates for one LAN display, plus ephemeral mutual TLS for local SOME/IP."""
from __future__ import annotations
from pathlib import Path
import ctypes as ct
from ctypes import wintypes as wt
from datetime import datetime, timedelta, timezone
import hashlib,ipaddress,secrets,ssl,tempfile,os
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID,ExtendedKeyUsageOID

class Blob(ct.Structure):
    _fields_=[('length',wt.DWORD),('data',ct.POINTER(wt.BYTE))]

def protected(value:bytes,restore=False):
    """Windows user-scope DPAPI. No machine-wide key or custom crypto."""
    a=(wt.BYTE*len(value)).from_buffer_copy(value)
    source=Blob(len(value),a)
    result=Blob()
    crypt=ct.WinDLL('crypt32',use_last_error=True)
    func=crypt.CryptUnprotectData if restore else crypt.CryptProtectData
    ok=func(ct.byref(source),None,None,None,None,1,ct.byref(result))
    if not ok:raise ct.WinError(ct.get_last_error())
    try:return ct.string_at(result.data,result.length)
    finally:ct.windll.kernel32.LocalFree(ct.cast(result.data,ct.c_void_p))

def pair(label,ip=None,days=60,usage=ExtendedKeyUsageOID.SERVER_AUTH,issuer=None,ip_constraint=None):
    key=ec.generate_private_key(ec.SECP256R1())
    now=datetime.now(timezone.utc)
    name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,label)])
    authority=usage is None
    issuername=name if not issuer else issuer[0].subject
    c=(x509.CertificateBuilder().subject_name(name).issuer_name(issuername)
       .serial_number(x509.random_serial_number()).public_key(key.public_key())
       .not_valid_before(now-timedelta(minutes=10)).not_valid_after(now+timedelta(days=days))
       .add_extension(x509.BasicConstraints(ca=authority,path_length=0 if authority else None),True)
       .add_extension(x509.KeyUsage(True,False,False,False,False,authority,authority,False,False),True)
       .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()),False))
    if ip_constraint is not None:
        c=c.add_extension(x509.NameConstraints(permitted_subtrees=[x509.IPAddress(ipaddress.ip_network(ip_constraint+'/32'))],excluded_subtrees=None),True)
    if ip is not None:c=c.add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(ip))]),False)
    if usage is not None:c=c.add_extension(x509.ExtendedKeyUsage([usage]),False)
    signer=issuer[1] if issuer else key
    c=c.add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(signer.public_key()),False)
    return c.sign(signer,hashes.SHA256()),key

def pem(cert):return cert.public_bytes(serialization.Encoding.PEM)
def priv(key,password=None):
    protect=serialization.BestAvailableEncryption(password) if password else serialization.NoEncryption()
    return key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,protect)

def load(ctx,identity,folder):
    password=secrets.token_urlsafe(32).encode('ascii')
    with tempfile.NamedTemporaryFile(dir=folder,delete=False,prefix='temporary-',suffix='.pem') as buf:
        buf.write(pem(identity[0])+priv(identity[1],password))
    try:ctx.load_cert_chain(buf.name,password=password)
    finally:Path(buf.name).unlink(missing_ok=True)
    ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    ctx.options|=ssl.OP_NO_COMPRESSION
    return ctx

def lan_cert(ip,folder):
    folder.mkdir(exist_ok=True,parents=True)
    # Sign exactly one host. The issuer key stays in this function only.
    # Persist the DPAPI-protected server key and both PUBLIC certificates.
    box=folder/('display-'+ip+'.dpapi')
    identity=None
    if box.is_file():
        try:
            data=protected(box.read_bytes(),True)
            begin=data.index(b'-----BEGIN PRIVATE KEY-----')
            cert,anchor=x509.load_pem_x509_certificates(data[:begin])
            key=serialization.load_pem_private_key(data[begin:],None)
            cert.verify_directly_issued_by(anchor)
            if cert.not_valid_after_utc>datetime.now(timezone.utc)+timedelta(days=2) and ipaddress.ip_address(ip) in cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.IPAddress):
                identity=(cert,key)
        except (ValueError,OSError,TypeError,x509.ExtensionNotFound):pass
    if not identity:
        issuer=pair('MMI local '+ip+' single-host CA',None,days=91,usage=None,ip_constraint=ip)
        identity=pair('MMI display '+ip,ip,days=90,issuer=issuer)
        anchor=issuer[0]
        del issuer
        data=protected(pem(identity[0])+pem(anchor)+priv(identity[1]))
        tmp=box.with_suffix('.'+str(os.getpid())+'.part')
        tmp.write_bytes(data)
        os.replace(tmp,box)
    (folder/('lan-root-'+ip+'.cer')).write_bytes(anchor.public_bytes(serialization.Encoding.DER))
    der=identity[0].public_bytes(serialization.Encoding.DER)
    (folder/('lan-host-'+ip+'.cer')).write_bytes(der)
    context=load(ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER),identity,folder)
    context.set_alpn_protocols(['http/1.1'])
    return context,hashlib.sha256(der).hexdigest().upper()

def service_pair(folder):
    issuer=pair('Local MMI temporary service CA',None,days=2,usage=None)
    service=pair('cluster-gateway','127.0.0.1',days=1,issuer=issuer)
    client=pair('MMI interface',None,days=1,usage=ExtendedKeyUsageOID.CLIENT_AUTH,issuer=issuer)
    server=load(ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER),service,folder)
    peer=load(ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT),client,folder)
    for c in (server,peer):
        c.minimum_version=ssl.TLSVersion.TLSv1_3
        c.load_verify_locations(cadata=pem(issuer[0]).decode('ascii'))
        c.verify_mode=ssl.CERT_REQUIRED
    return server,peer
