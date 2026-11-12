from run_stage2 import *
prompt=('Architectural visualization of ONE tall freestanding THREE-STOREY Chinese wooden library tower. '
 'Three stacked occupied floors: ground floor door and windows, second floor windows and balcony, third floor windows, each floor clearly separated by a tiled eave. '
 'Compact rectangular building, five bays wide, height similar to width. Entire building visible, roof and base uncropped. '
 'Three-quarter southeast view, central building occupies most of image, see front and right side. '
 'Dark aged timber columns, pale plaster, recessed wooden lattice windows, thick charcoal grey clay tile roofs, hip-and-gable top roof. '
 'Stone plinth with short front steps, open stone paved teaching terrace. '
 'ONE crooked ancient pine at far right foreground clear of building, sparse bamboo, distant blue grey mountains. '
 'Semi-realistic 3D Chinese cultivation game environment, muted natural colors, soft bright morning light, clear structure, restrained ornament.')
prompt=('A single freestanding three-story Chinese library, three equal-width stacked floors, '
 'each floor has a row of dark timber lattice windows, three grey tiled roofs, '
 'five-bay rectangular wooden facade, central ground floor doorway, stone base and short steps. '
 'Entire building centered in frame, full roof and base visible, three-quarter view. '
 'One crooked pine on the right, stone courtyard, distant mountains. '
 'Semi realistic 3D game environment, weathered brown wood and grey plaster, soft morning daylight.')
api=json.loads((OUT/'candidate_a.api.json').read_text('utf8'))
ui=json.loads((OUT/'candidate_a.json').read_text('utf8'))
for nid,node in api.items():
    inp=node['inputs'];kind=node['class_type']
    if kind=='CLIPTextEncodeSDXL':
        if node['_meta']['title'].startswith('03'):
            inp['text_g']=prompt;inp['text_l']=prompt
        else:
            inp['text_g']+=', single storey, one floor, low sprawling courtyard, side wings, multiple buildings, people, cropped building'
            inp['text_l']=inp['text_g']
    if kind=='KSampler':inp['seed']=2026111623
    if kind=='SaveImage':inp['filename_prefix']='PhysicsCultivation/scenes/'+OUT.name+'/candidate_c'
    un=next(n for n in ui['nodes'] if str(n['id'])==nid)
    if kind=='CLIPTextEncodeSDXL':un['widgets_values'][-2:]=[inp['text_g'],inp['text_l']]
    if kind=='KSampler':un['widgets_values'][0]=inp['seed']
    if kind=='SaveImage':un['widgets_values'][0]=inp['filename_prefix']
paths=run(api,ui,'candidate_c')
config=json.loads((OUT/'stage2_config.json').read_text('utf8'));config['render_image']=paths[0]
config['scene']['prompt']=prompt;config['seed']=2026111623
write_json(OUT/'stage2_config.json',config);prepare(OUT/'stage2_config.json')

