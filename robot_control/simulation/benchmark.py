"""Replay real observations through compatible SmolVLA checkpoints, without hardware."""

import json
from pathlib import Path

import numpy as np

from robot_control import config
from robot_control.simulation.core import motion_metrics, validate_noise_scale

BANK_DIR = config.PROJECT_ROOT / 'robot_control_data' / 'simulation' / 'references-cycle'
RUNS_DIR = config.PROJECT_ROOT / 'outputs' / 'simulation'


def import_diagnostic(source: Path, destination: Path = BANK_DIR) -> Path:
    """Turn the previously verified offline diagnostic into a reusable, small bank."""
    import pandas as pd

    destination.mkdir(parents=True, exist_ok=True)
    data = pd.read_parquet(source / 'cercle/data/chunk-000/file-000.parquet')
    images = np.load(source / 'sample_frames.npz', allow_pickle=False)
    arrays = {}
    samples = []
    for ep, offset, seconds in [(0, 0., range(10)), (5, 46.4, range(7))]:
        group = data[data.episode_index == ep].sort_values('frame_index')
        state, action = np.stack(group['observation.state']), np.stack(group.action)
        if ep == 0:
            arrays['episode_0_demo'] = state
            cycle_frames = len(state)
        held = np.where((action[:, 5] < 8) & (state[:, 5] - action[:, 5] > 3))[0]
        goal = state[held[0], :4] if len(held) else np.zeros(4)
        for sec in seconds:
            index, frame = len(samples), sec * 30
            for view in ('globale', 'gauche', 'droite'):
                suffix = str(round(offset + sec, 1)) if ep else str(sec)
                arrays[f'{index}_{view}'] = images[f'{view}_{suffix}']
            arrays[f'{index}_state'] = state[frame]
            arrays[f'{index}_truth'] = action[frame:frame + 50]
            arrays[f'{index}_goal'] = goal
            samples.append({'episode': ep, 'frame': frame, 'task': 'Pick the orange circle and place it in the exchange zone'})
    np.savez_compressed(destination / 'observations.npz', **arrays)
    (destination / 'bank.json').write_text(json.dumps({'label': 'Cercle v1 : épisode 0 complet et observations de contrôle de l’épisode 5',
        'cycles': [{'episode': 0, 'frames': cycle_frames}],
        'cameras': ['globale', 'gauche', 'droite'], 'fps': 30, 'samples': samples}, ensure_ascii=False, indent=2), encoding='utf-8')
    np.savez_compressed(destination / 'clips.npz', demo=arrays['episode_0_demo'])
    return destination


def compare_cycle(model, manifest, observations, progress=None):
    """Replay one complete episode with recorded feedback, never invent missing commands."""
    if not manifest.get('cycles'):
        raise ValueError('Cette banque ne contient pas de cycle complet ; réimportez les enregistrements.')
    cycle = manifest['cycles'][0]
    selected = sorted(((i, s) for i, s in enumerate(manifest['samples']) if s['episode'] == cycle['episode']),
                      key=lambda pair: pair[1]['frame'])
    if not selected or selected[0][1]['frame'] != 0:
        raise ValueError('La première observation du cycle manque.')
    clips = {'demo': observations[f"episode_{cycle['episode']}_demo"]}
    for scale, name in [(1., 'habituel'), (.5, 'reduit'), (0., 'stable')]:
        parts = []
        for position, (index, sample) in enumerate(selected):
            end = selected[position + 1][1]['frame'] if position + 1 < len(selected) else cycle['frames']
            count = end - sample['frame']
            trace = model.predict({v: observations[f'{index}_{v}'] for v in manifest['cameras']},
                observations[f'{index}_state'], sample['task'], scale, seed=1000 + sample['frame'],
                goal=observations[f'{index}_goal'])
            if count <= 0 or count > len(trace):
                raise ValueError('Des images manquent pour couvrir le cycle sans interruption.')
            parts.append(trace[:count])
            if progress:
                progress(f'Cycle complet : {name}, observation {position + 1}/{len(selected)}')
        clips[name] = np.concatenate(parts)
    return clips


def import_dataset(source: Path, destination: Path = BANK_DIR) -> Path:
    """Build a bank from local LeRobot episodes, using their true camera names and video offsets."""
    import av
    import pandas as pd

    info = json.loads((source / 'meta/info.json').read_text(encoding='utf-8'))
    if info['fps'] != 30:
        raise ValueError('Ce banc utilise actuellement des épisodes enregistrés à 30 Hz.')
    views = [k.removeprefix('observation.images.') for k, v in info['features'].items() if v['dtype'] == 'video']
    episodes = pd.concat(pd.read_parquet(p) for p in sorted((source / 'meta/episodes').rglob('*.parquet')))
    data = pd.concat(pd.read_parquet(p) for p in sorted((source / 'data').rglob('*.parquet')))
    tasks = pd.read_parquet(source / 'meta/tasks.parquet')
    arrays, samples, cycles = {}, [], []
    for _, episode in episodes.head(2).iterrows():
        group = data[data.episode_index == int(episode.episode_index)].sort_values('frame_index')
        state, action = np.stack(group['observation.state']), np.stack(group.action)
        if state.shape[1] != 6 or action.shape[1] != 6:
            raise ValueError('La banque attend des enregistrements bruts à six articulations.')
        held = np.where((action[:, 5] < 8) & (state[:, 5] - action[:, 5] > 3))[0]
        if not len(held):
            continue
        arrays[f'episode_{int(episode.episode_index)}_demo'] = state
        cycles.append({'episode': int(episode.episode_index), 'frames': len(state)})
        for frame in range(0, len(group), 30):
            index = len(samples)
            for view in views:
                key = f'videos/observation.images.{view}'
                chunk, file = int(episode[f'{key}/chunk_index']), int(episode[f'{key}/file_index'])
                video = source / 'videos' / f'observation.images.{view}' / f'chunk-{chunk:03d}' / f'file-{file:03d}.mp4'
                timestamp = float(episode[f'{key}/from_timestamp']) + frame / 30
                with av.open(str(video)) as container:
                    stream = container.streams.video[0]
                    container.seek(int(max(0, timestamp - .1) / stream.time_base), stream=stream)
                    image = next((f.to_ndarray(format='rgb24') for f in container.decode(stream)
                                  if f.pts is not None and float(f.pts * stream.time_base) >= timestamp - 1e-3), None)
                if image is None:
                    raise ValueError(f'Image manquante : {view}, épisode {episode.episode_index}, image {frame}')
                arrays[f'{index}_{view}'] = image
            arrays[f'{index}_state'], arrays[f'{index}_truth'], arrays[f'{index}_goal'] = state[frame], action[frame:frame + 50], state[held[0], :4]
            task_index = int(group.iloc[frame].task_index)
            task = str(tasks[tasks.task_index == task_index].index[0])
            samples.append({'episode': int(episode.episode_index), 'frame': frame, 'task': task})
    if not samples:
        raise ValueError('Aucun épisode avec une saisie détectée.')
    destination.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(destination / 'observations.npz', **arrays)
    (destination / 'bank.json').write_text(json.dumps({'label': source.name, 'cameras': views, 'fps': 30, 'samples': samples, 'cycles': cycles},
                                                   ensure_ascii=False, indent=2), encoding='utf-8')
    np.savez_compressed(destination / 'clips.npz', demo=arrays[f"episode_{cycles[0]['episode']}_demo"])
    return destination


class Proposer:
    """Load a complete safetensors checkpoint strictly; never create a Robot or Camera."""
    def __init__(self, source: str):
        import torch
        from huggingface_hub import snapshot_download
        from safetensors.torch import load_file
        from lerobot.policies.smolvla.configuration_smolvla import SmolVLAConfig
        from lerobot.policies.smolvla.modeling_smolvla import SmolVLAPolicy
        from lerobot.policies.factory import make_pre_post_processors

        self.torch = torch
        torch.set_num_threads(min(4, torch.get_num_threads()))
        folder = Path(source).expanduser()
        if not folder.is_dir():
            folder = Path(snapshot_download(source, allow_patterns=['*.json', '*.safetensors']))
        cfg = SmolVLAConfig.from_pretrained(str(folder))
        cfg.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        cfg.load_vlm_weights = False
        support = config.PROJECT_ROOT / 'outputs/diagnostic-smolvla-v1/vlm-support'
        if cfg.vlm_model_name != 'HuggingFaceTB/SmolVLM2-500M-Video-Instruct' or not support.is_dir():
            support = Path(snapshot_download(cfg.vlm_model_name, allow_patterns=['*.json', '*.txt', '*.model', '*.jinja']))
        cfg.vlm_model_name = str(support)
        self.cfg = cfg
        self.policy = SmolVLAPolicy(cfg)
        self.policy.load_state_dict(load_file(folder / 'model.safetensors'), strict=True, assign=True)
        self.policy.to(cfg.device).eval()
        self.pre, self.post = make_pre_post_processors(cfg, pretrained_path=str(folder),
            preprocessor_overrides={'device_processor': {'device': cfg.device}, 'tokenizer_processor': {'tokenizer_name': str(support)}},
            postprocessor_overrides={'device_processor': {'device': 'cpu'}})
        self.source = str(folder)
        pipeline = json.loads((folder / 'policy_preprocessor.json').read_text(encoding='utf-8'))
        self.rename = next((step['config'].get('rename_map', {}) for step in pipeline['steps']
                            if step['registry_name'] == 'rename_observations_processor'), {})

    def predict(self, images: dict, state, task: str, noise_scale=1., seed=1000, goal=None):
        torch = self.torch
        scale = validate_noise_scale(noise_scale)
        state = np.asarray(state, dtype=np.float32)
        expected = self.cfg.input_features['observation.state'].shape[0]
        if expected == 10 and len(state) == 6 and goal is not None:
            state = np.concatenate([state, np.asarray(goal, dtype=np.float32)])
        if state.shape != (expected,):
            raise ValueError(f'Ce modèle attend {expected} valeurs d’état ; la banque en fournit {len(state)}.')
        supplied = {self.rename.get('observation.images.' + name, 'observation.images.' + name) for name in images}
        if set(self.cfg.image_features) - supplied:
            raise ValueError('Les caméras de cette banque ne correspondent pas à celles du modèle. Importez les données du bon montage.')
        obs = {'observation.images.' + name: torch.from_numpy(np.ascontiguousarray(image)).permute(2, 0, 1).float().div(255).unsqueeze(0)
               for name, image in images.items()}
        obs['observation.state'] = torch.tensor(state).unsqueeze(0)
        obs['task'] = [task]
        self.policy.reset()
        self.pre.reset()
        self.post.reset()
        generator = torch.Generator(device=self.cfg.device).manual_seed(seed)
        noise = torch.randn((1, self.cfg.chunk_size, self.cfg.max_action_dim), generator=generator, device=self.cfg.device) * scale
        with torch.inference_mode():
            result = self.post(self.policy.predict_action_chunk(self.pre(obs), noise=noise)).detach().cpu().numpy()[0]
        if result.ndim != 2 or result.shape[1] != 6 or not np.isfinite(result).all():
            raise ValueError('Le modèle n’a pas produit six commandes finies par image.')
        return result


def run_benchmark(source: str, output: Path, bank: Path = BANK_DIR, log=print) -> dict:
    manifest = json.loads((bank / 'bank.json').read_text(encoding='utf-8'))
    observations = np.load(bank / 'observations.npz', allow_pickle=False)
    proposer = Proposer(source)
    output.mkdir(parents=True, exist_ok=False)
    records, examples = [], {}
    for index, sample in enumerate(manifest['samples']):
        truth = observations[f'{index}_truth']
        for scale, name in [(1., 'habituel'), (.5, 'reduit'), (0., 'stable')]:
            trace = proposer.predict({v: observations[f'{index}_{v}'] for v in manifest['cameras']},
                observations[f'{index}_state'], sample['task'], scale, seed=1000 + sample['frame'], goal=observations[f'{index}_goal'])
            length = min(len(trace), len(truth))
            record = {**sample, 'noise_scale': scale, **motion_metrics(trace),
                      'mae': np.abs(trace[:length] - truth[:length]).mean(0).tolist()}
            records.append(record)
            if index == 0:
                examples[name] = trace
        log(f"Observation {index + 1}/{len(manifest['samples'])} calculée.")
    clips = compare_cycle(proposer, manifest, observations, log) if manifest.get('cycles') else {'demo': observations['0_truth'], **examples}
    np.savez_compressed(output / 'clips.npz', **clips)
    result = {'model': source, 'bank': manifest, 'samples': records,
              'limitation': 'Observations réelles enregistrées ; aucune réussite de saisie mesurée.'}
    (output / 'results.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return result
