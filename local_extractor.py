"""Optional CPU-only value proposal from pinned SmolLM2 or Qwen. Source grammar and evidence gate never trust it."""
import hashlib,json
from pathlib import Path
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer
MODEL='HuggingFaceTB/SmolLM2-135M-Instruct'
REVISION='12fd25f77366fa6b3b4b768ec3050bf629380bac'
HASHES={'model_quantized.onnx':'ecc1a19eece6494e2963cf74f78ace35916e8d0b803168ddd41db00979f18e39','tokenizer.json':'9ca9acddb6525a194ec8ac7a87f24fbba7232a9a15ffa1af0c1224fcd888e47c'}
QWEN_MODEL='onnx-community/Qwen2.5-0.5B-Instruct-ONNX'
QWEN_REVISION='aaabb83c90b732de9a0b4408002d099d92969cd1'
QWEN_HASHES={'model_quantized.onnx':'81513698aadae10741b830c5951185be0f6ca0b4429bc6317b309c8174c17dda','tokenizer.json':'29503e9663ee5b7f65e04bb44f7225f2607fcd7995d7803632f42156db47ecfe'}
class LocalExtractor:
    def __init__(self,directory,model='smol'):
        if model not in ('smol','qwen'):raise ValueError('unsupported model selection')
        self.model=model
        hashes=HASHES if model=='smol' else QWEN_HASHES
        self.kv_heads=3 if model=='smol' else 2
        d=Path(directory)
        for name,h in hashes.items():
            with (d/name).open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=h:raise ValueError('model asset hash mismatch')
        opt=ort.SessionOptions();opt.intra_op_num_threads=2;opt.inter_op_num_threads=1;ort.disable_telemetry_events()
        self.session=ort.InferenceSession(str(d/'model_quantized.onnx'),sess_options=opt,providers=['CPUExecutionProvider'])
        self.tokenizer=Tokenizer.from_file(str(d/'tokenizer.json'))
        self.past_names=[i.name for i in self.session.get_inputs() if i.name.startswith('past_key_values')]
        self.stop={self.tokenizer.token_to_id('<|im_end|>'),self.tokenizer.token_to_id('<|endoftext|>'),2}
        self.tokens=0;self.calls=0
    def propose(self,clause):
        # Input is an untrusted string; no tools whatsoever are enabled in the model.
        # Grammar assigns repository and metric; model independently extracts the
        # asserted value only. It cannot expand the allowed grammar or release a claim.
        from text_agent import parse_clause
        candidate=parse_clause(clause)
        if not candidate or 'repo' not in candidate:return None
        system='Extract the exact asserted value only. Reply with a number, true, false, or the exact text. No explanation.'
        examples=[('blue/tool has 42 stars','42'),('red/pkg is not archived','false'),('red/pkg is archived','true'),('red/pkg is licensed under MIT','MIT'),('purple/lib has default branch main','main')]
        prompt='<|im_start|>system\n'+system+'<|im_end|>\n'
        for q,a in examples:
            prompt+='<|im_start|>user\n'+q+'<|im_end|>\n<|im_start|>assistant\n'+a+'<|im_end|>\n'
        prompt+='<|im_start|>user\n'+clause+'<|im_end|>\n<|im_start|>assistant\n'
        ids=self.tokenizer.encode(prompt,add_special_tokens=False).ids
        if len(ids)>2048:return None
        past={name:np.empty((1,self.kv_heads,0,64),np.float32) for name in self.past_names};out_ids=[];pos=0;seq=ids;self.calls+=1
        for _ in range(80):
            inps={'input_ids':np.array([seq],np.int64),'attention_mask':np.ones((1,pos+len(seq)),np.int64),'position_ids':np.arange(pos,pos+len(seq),dtype=np.int64)[None,:],**past}
            outs=self.session.run(None,inps);tok=int(np.argmax(outs[0][0,-1]));out_ids.append(tok)
            if tok in self.stop:break
            pos+=len(seq);seq=[tok];past=dict(zip(self.past_names,outs[1:]))
        self.tokens+=len(ids)+len(out_ids)
        self.last_raw=self.tokenizer.decode(out_ids,skip_special_tokens=True).strip()
        try:
            metric=candidate['metric'];raw=self.last_raw
            if metric in ('stars','forks','open issues (includes pull requests)'):value=int(raw.replace(',',''))
            elif metric=='archived' and raw.lower() in ('true','false'):value=raw.lower()=='true'
            elif metric in ('license','default branch'):value=raw
            else:return None
            return {'repo':candidate['repo'],'metric':metric,'claimed':value}
        except (ValueError,TypeError):return None
