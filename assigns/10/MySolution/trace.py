"""Reproducible source-to-result trace for the explanation and slides."""
import json
from pathlib import Path
from .Assig07.service import L


def main():
    source='let x = 1 + 2 in x * 4 end'
    expression,typ=L.d0exp_parse_and_typecheck(source)
    result={'source':source,'tokens':[[t.kind,t.text,t.offset] for t in L._tokens(source)],
            'ast':repr(expression),'type':L.format_type(typ),
            'value':L.d0val_format(L.d0exp_evaluate(expression)),
            'python_tail':L.d0exp_compile(expression).splitlines()[-12:],
            'javascript_tail':L.d0exp_compile_js(expression).splitlines()[-12:]}
    folder=Path(__file__).parent/'evidence';folder.mkdir(exist_ok=True)
    (folder/'lambda-trace.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))


if __name__=='__main__': main()
