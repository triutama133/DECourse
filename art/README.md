# Pictures

All pictures of the job simulator, the interview simulator, the moving lesson animations and the film on the first page are made with
[Blender](https://www.blender.org) from the scripts in `art/blender/`. There are no downloaded models or textures.

You only need Blender to change a picture. The finished files are in `app/img/`.

```bash
blender -b --python art/blender/people.py -- /tmp/people                      # everybody, three moods (about 5 minutes)
blender -b --python art/blender/people.py -- /tmp/people kopiku-rina          # one person
blender -b --python art/blender/scenes.py -- /tmp/scenes hq-kopiku room-kopiku desk-0-ok pipeline
blender -b --python art/blender/props.py -- /tmp/props                        # the small objects of the lesson animations
bash art/blender/pack.sh /tmp/people /tmp/scenes /tmp/props                         # small WebP files and the film (needs ffmpeg)
```

- `kit.py`: shapes, colours, lights, camera
- `people.py`: one function builds a person; the table `PEOPLE` says what each one looks like
- `scenes.py`: buildings, meeting rooms, the desk (three career levels, day and evening), the pipeline film
- `props.py`: robot, database, bucket and the other objects in `app/js/lesson-scenes.js`

`node scripts/verify_simulators.js` fails if a scene needs a picture that is not there, and
`node scripts/test_lesson_scenes.js` checks the lesson animations.
