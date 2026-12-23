from pathlib import Path
import json, math, re
ROOT = Path(__file__).resolve().parents[1]
class ValidationError(ValueError): pass

def load(path):
    p = Path(path)
    if p.stat().st_size > 2_000_000: raise ValidationError('JSON input exceeds 2 MB limit')
    def pairs(items):
        out = {}
        for k,v in items:
            if k in out: raise ValidationError('Duplicate JSON key')
            out[k]=v
        return out
    def invalid(x): raise ValidationError('Non-finite JSON number')
    return json.loads(p.read_text(encoding='utf-8-sig'), object_pairs_hook=pairs, parse_constant=invalid)

def validate(value, schema, path='$'):
    """Strict subset of JSON Schema used by the published project schemas."""
    if 'anyOf' in schema:
        for choice in schema['anyOf']:
            try: validate(value, choice, path); return
            except ValidationError: pass
        raise ValidationError(path + ': no allowed alternative')
    types={'object':lambda v:isinstance(v,dict),'array':lambda v:isinstance(v,list),'string':lambda v:isinstance(v,str),'number':lambda v:type(v) in (int,float) and -1.7976931348623157e308 <= v <= 1.7976931348623157e308 and (type(v) is int or math.isfinite(v)),'integer':lambda v:type(v) is int,'boolean':lambda v:type(v) is bool,'null':lambda v:v is None}
    if 'type' in schema and not types[schema['type']](value): raise ValidationError(path+': invalid type')
    if 'enum' in schema and value not in schema['enum']: raise ValidationError(path+': invalid enum')
    if isinstance(value,dict):
        props=schema.get('properties',{})
        if not set(schema.get('required',[])) <= value.keys(): raise ValidationError(path+': missing required field')
        if schema.get('additionalProperties') is False and value.keys()-props.keys(): raise ValidationError(path+': unexpected field')
        for k,v in value.items():
            if k in props: validate(v,props[k],path+'.'+k)
    if isinstance(value,list):
        if len(value)<schema.get('minItems',0) or len(value)>schema.get('maxItems',100000): raise ValidationError(path+': invalid array size')
        if schema.get('uniqueItems') and len({json.dumps(x,sort_keys=True) for x in value})!=len(value): raise ValidationError(path+': duplicates')
        for i,v in enumerate(value): validate(v,schema.get('items',{}),path+'['+str(i)+']')
    if isinstance(value,str):
        if len(value)<schema.get('minLength',0) or len(value)>schema.get('maxLength',100000): raise ValidationError(path+': invalid text length')
        if 'pattern' in schema and not re.fullmatch(schema['pattern'],value): raise ValidationError(path+': pattern mismatch')
    if type(value) in (int,float):
        if value<schema.get('minimum',-math.inf) or value>schema.get('maximum',math.inf): raise ValidationError(path+': out of range')

def checked(value, name):
    validate(value,load(ROOT/'schemas'/f'{name}.schema.json'))
    return value

def digest(value):
    import hashlib
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def save(path,value):
    p=Path(path); p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf-8')
