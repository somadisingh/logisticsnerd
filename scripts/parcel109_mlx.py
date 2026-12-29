"""Serve the frozen 109 coverage adapter with the original MLX guide."""
from http.server import HTTPServer
import io
import json
import os

from parcel5_baseline import adapter_paths


def uses_coverage(schema):
    return isinstance(schema, dict) and isinstance(schema.get('properties'), dict) and (
        'coverage' in schema['properties']
    )


def main():
    import guide_mlx as guide
    from parcel_sft_model import specialize

    paths = adapter_paths()
    guide.mx.random.seed(41)
    model, tokenizer = guide.load(str(guide.MODEL), tokenizer_config={
        'trust_remote_code': False, 'local_files_only': True})
    guide.model, guide.tokenizer = model, tokenizer
    guide.vocab = guide.grammar_tokenizer(tokenizer._tokenizer, guide.MODEL, tokenizer.eos_token_ids)
    activate = specialize(model, paths['coverage'])
    activate(False)

    variant = os.environ.get('LOGISTICS_PARCEL_VARIANT', '109')
    net = model.language_model
    original_head = net.lm_head
    if variant == 'pre7':
        from parcel_pre7_frozen import load_heads
        route, heads = load_heads(original_head, paths['coverage'])
    elif variant == '109':
        def route(body):
            return 'coverage' if uses_coverage(body['format']) else 'stock'
        heads = {}
    else:
        raise ValueError('Unknown parcel variant')

    class Selector(guide.Selector):
        def do_POST(self):
            if self.path != '/api/chat' or self.headers.get('Origin') or self.headers.get_content_type() != 'application/json':
                return self.send_error(403)
            try:
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 65536:
                    return self.send_error(413)
                raw = self.rfile.read(size)
                body = json.loads(raw)
                task = route(body)
                enabled = task == 'coverage'
            except (ValueError, TypeError, KeyError, AttributeError, IndexError):
                return self.send_error(400)
            # HTTPServer processes requests serially. Restore stock even on failure.
            original = self.rfile
            try:
                self.rfile = io.BytesIO(raw)
                activate(enabled)
                net.lm_head = heads.get(task, original_head)
                if enabled:
                    guide.topic_cache.cache_clear()
                return super().do_POST()
            finally:
                self.rfile = original
                net.lm_head = original_head
                activate(False)
                if enabled:
                    guide.topic_cache.cache_clear()

    with HTTPServer(('127.0.0.1', int(os.environ['LOGISTICS_GUIDE_OLLAMA_PORT'])), Selector) as server:
        print('Verified parcel model', variant, 'coverage and heads', sorted(heads), flush=True)
        server.serve_forever()


if __name__ == '__main__':
    main()
