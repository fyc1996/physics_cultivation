from run import *
g=('(a tall freestanding three-storey Chinese timber pagoda library:1.5), '
 '(complete building standing on the left rocky terrace:1.3), '
 '(a gnarled ancient pine with a curved trunk and broad sideways branches at center right:1.4), '
 'stone stairs winding up between library and pine, a small low teaching pavilion at far right. '
 'Medium-wide architectural composition, handcrafted semi-realistic 3D game environment, warm sunlight on aged brown wood, cool blue-grey rock, green mountain sanctuary.')
l=('Three visible stacked habitable storeys, each with dark wooden lattice windows and a projecting charcoal grey tiled eave. '
 'Compact tall rectangular tower, stone plinth, carved timber columns, full roof ridge and base in frame. '
 'Crooked pine rooted in a separate rocky terrace to the right, horizontal dark green needle canopy, stone stairs and low railings in foreground. '
 'Few small robed scholars, flowering shrubs and moss, softly sunlit layered mountains behind, clear bright air.')
n=('sprawling courtyard complex, continuous row of buildings, multiple towers, cropped building, '
 'foreground tree blocking tower, round broadleaf tree, dark storm clouds, monochrome, heavy fog, aerial view, '
 'anime, cartoon, flat painting, photography, plastic, neon, gold palace, text, watermark, collage')
g=('(three-story Chinese pagoda tower:1.6), (tall wooden library building:1.4), '
 'three stacked floors with windows and balconies, dark grey tiled roofs, '
 'full building on the left, crooked old pine on the right, stone staircase between them, '
 'mountain monastery, semi-realistic 3D game art, warm sunlight, brown wood and cool grey rock')
l=g
n='single story, low pavilion, sprawling courtyard, multiple buildings, cropped tower, closeup, anime, cartoon, dark scene, text, watermark'
for nid,node in api.items():
    if node['class_type']=='CLIPTextEncodeSDXL':
        positive=node['_meta']['title'].startswith('03');inp=node['inputs']
        inp['text_g']=g if positive else n;inp['text_l']=l if positive else n
        un=next(x for x in ui['nodes'] if str(x['id'])==nid)
        un['widgets_values'][-2:]=[inp['text_g'],inp['text_l']]
    if node['class_type']=='SaveImage':
        node['inputs']['filename_prefix']='PhysicsCultivation/scenes/'+OUT.name+'/prompt_v3'
        next(x for x in ui['nodes'] if str(x['id'])==nid)['widgets_values'][0]=node['inputs']['filename_prefix']
runner.run(api,ui,'prompt_v3')
