"""Geometry-based measurement must not turn orange triangle faces into circles."""
import cv2
import numpy as np
import pytest
from robot_control.auto.dji_measure import detect_dji_pieces
from robot_control.twin.camera import Camera
from robot_control.target.conformity import PIECE_TOP_Z

ORIGIN=(438.8,-172.8)


def scene(shapes):
    r=np.array([2.9,.05,.1]);rotation=cv2.Rodrigues(r)[0]
    camera=Camera(450.,0.,r,-rotation@np.array([.49,-.13,.26]),608,1080)
    empty=np.full((1080,608,3),(45,95,55),np.uint8)
    image=empty.copy()
    for shape,centre,angle in shapes:
        if shape=='triangle':
            height=np.sqrt(31**2-14**2)
            points=np.array([[0,2*height/3],[-14,-height/3],[14,-height/3]])/1000
        elif shape=='circle':
            t=np.linspace(0,2*np.pi,100,endpoint=False);points=.014*np.c_[np.cos(t),np.sin(t)]
        elif shape=='hexagon':
            t=np.arange(6)*np.pi/3;points=.014*np.c_[np.cos(t),np.sin(t)]
        else:
            t=np.arange(10)*np.pi/5;radii=np.where(np.arange(10)%2==0,.015,.007)
            points=radii[:,None]*np.c_[np.cos(t),np.sin(t)]
        a=np.radians(angle);rot=np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]])
        xy=points@rot.T+centre
        top=camera.project(np.c_[xy,np.full(len(xy),PIECE_TOP_Z)]).astype(np.int32)
        bottom=camera.project(np.c_[xy,np.zeros(len(xy))]).astype(np.int32)
        cv2.fillConvexPoly(image,cv2.convexHull(np.vstack([top,bottom])),(140,12,8))
        colour=(245,82,35) if shape!='star' else (30,180,120)
        cv2.fillPoly(image,[top],colour)
    return cv2.cvtColor(image,cv2.COLOR_RGB2BGR),empty,camera


@pytest.mark.parametrize('angle',[0,90,180])
def test_orange_top_and_red_side_are_one_triangle_with_main_apex(angle):
    centre=np.array([.49,-.13]);image,empty,camera=scene([('triangle',centre,angle)])
    result=detect_dji_pieces(image,empty,camera,ORIGIN)
    assert len(result)==1 and result[0].shape=='triangle'
    assert np.linalg.norm(np.array(result[0].centre_mat_mm)-centre*1000)<2
    assert result[0].angle_deg is not None
    expected=(90+angle+180)%360-180
    assert abs((result[0].angle_deg-expected+180)%360-180)<5


def test_two_separate_triangles_are_not_merged():
    image,empty,camera=scene([('triangle',[.46,-.15],0),('triangle',[.52,-.10],180)])
    assert len(detect_dji_pieces(image,empty,camera,ORIGIN))==2


@pytest.mark.parametrize('shape',['circle','hexagon','star'])
def test_shape_is_geometric_not_inferred_from_orange_colour(shape):
    image,empty,camera=scene([(shape,[.49,-.13],0)])
    result=detect_dji_pieces(image,empty,camera,ORIGIN)
    assert len(result)==1 and result[0].shape==shape


def test_empty_image_does_not_invent_a_requested_piece():
    image,empty,camera=scene([])
    assert detect_dji_pieces(image,empty,camera,ORIGIN)==[]


def test_equilateral_triangle_does_not_invent_main_apex():
    from robot_control.auto.dji_measure import _triangle
    corners=np.array([[0,17.3205],[-15,-8.66025],[15,-8.66025]],np.float32)
    points=np.concatenate([a[None]+np.linspace(0,1,80)[:,None]*(b-a) for a,b in zip(corners,np.roll(corners,-1,axis=0))])
    fitted,tip=_triangle(points)
    assert fitted is not None and tip is None


@pytest.mark.parametrize('angle',range(0,360,15))
def test_main_apex_is_correct_over_full_rotation_not_only_the_real_example(angle):
    image,empty,camera=scene([('triangle',[.49,-.13],angle)])
    result=detect_dji_pieces(image,empty,camera,ORIGIN)
    assert len(result)==1 and result[0].shape=='triangle'
    if result[0].angle_deg is not None:
        assert abs((result[0].angle_deg-(90+angle)+180)%360-180)<5


def test_equilateral_remains_ambiguous_with_high_resolution_margin():
    from robot_control.auto.dji_measure import _triangle
    corners=np.array([[0,17.3205],[-15,-8.66025],[15,-8.66025]],np.float32)
    points=np.concatenate([a[None]+np.linspace(0,1,80)[:,None]*(b-a) for a,b in zip(corners,np.roll(corners,-1,axis=0))])
    _,tip=_triangle(points,.05)
    assert tip is None


def test_circle_classification_handles_mild_elliptical_projection():
    from robot_control.auto.dji_measure import _round_shape
    from robot_control.target.conformity import contour_features
    t=np.linspace(0,2*np.pi,100,endpoint=False)
    points=np.c_[15*np.cos(t),12.5*np.sin(t)]
    assert _round_shape(points,contour_features(points))[0]=='circle'


def test_hexagon_is_not_turned_into_a_circle_by_ellipse_normalisation():
    from robot_control.auto.dji_measure import _round_shape
    from robot_control.target.conformity import contour_features
    t=np.arange(6)*np.pi/3
    points=np.c_[15*np.cos(t),12.5*np.sin(t)]
    dense=np.concatenate([a[None]+np.linspace(0,1,15)[:,None]*(b-a) for a,b in zip(points,np.roll(points,-1,axis=0))])
    assert _round_shape(dense,contour_features(dense))[0]=='hexagon'


def test_a_single_boundary_spike_does_not_turn_circle_into_unknown():
    from robot_control.auto.dji_measure import _round_shape
    from robot_control.target.conformity import contour_features
    t=np.linspace(0,2*np.pi,100,endpoint=False)
    radius=np.full(100,15.);radius[3]=18.
    points=radius[:,None]*np.c_[np.cos(t),np.sin(t)]
    assert _round_shape(points,contour_features(points))[0]=='circle'


def test_green_star_is_not_cut_by_bright_background_grid_lines():
    image,empty,camera=scene([('star',[.49,-.13],0)])
    rgb=cv2.cvtColor(image,cv2.COLOR_BGR2RGB);foreground=np.any(rgb!=empty,axis=2)
    green=foreground&(rgb[:,:,1]>rgb[:,:,0])&(rgb[:,:,1]>rgb[:,:,2])
    rgb[green]=[17,102,68]
    grid=empty.copy()
    for x in range(0,grid.shape[1],14):cv2.line(grid,(x,0),(x,grid.shape[0]-1),(245,210,90),4)
    rgb[~foreground]=grid[~foreground]
    result=detect_dji_pieces(cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR),grid,camera,ORIGIN)
    assert len(result)==1 and result[0].shape=='star'
    assert result[0].angle_deg is not None
def test_colour_processing_is_limited_to_square_without_resizing(monkeypatch):
    import robot_control.auto.dji_measure as module
    image,empty,camera=scene([('triangle',[.49,-.13],90)])
    sizes=[]
    original=module._top_face
    def measured(picture,body):sizes.append(picture.shape[:2]);return original(picture,body)
    monkeypatch.setattr(module,'_top_face',measured)
    found=module.detect_dji_pieces(image,empty,camera,ORIGIN)
    assert len(found)==1 and found[0].shape=='triangle'
    assert np.linalg.norm(np.asarray(found[0].centre_mat_mm)-[490,-130])<2
    assert sizes and all(h*w<image.shape[0]*image.shape[1]/3 for h,w in sizes)


@pytest.mark.parametrize('write_failure',[False,True])
def test_triangle_scores_and_numbered_overlay_are_saved_with_measurement(tmp_path,monkeypatch,write_failure):
    from pathlib import Path
    from robot_control.auto.camera_comparison import measure_images
    if write_failure:
        from robot_control.target import triangle_scores
        def fail(*args):raise OSError('disque indisponible')
        monkeypatch.setattr(triangle_scores,'save_overlay',fail)
    image,empty,camera=scene([('triangle',[.49,-.13],42)])
    result=measure_images('triangle',[image]*7,empty,camera,{},
        camera_for_picture=lambda image:camera,detector=detect_dji_pieces,diagnostic_folder=tmp_path)
    assert result['ok']
    reports=result['triangle_diagnostics']
    assert len(reports)==7
    assert all(r['accepted'] and len(r['candidates'])==3 for r in reports)
    assert all(r['score_kind']=='heuristic_not_probability' for r in reports)
    if write_failure:assert 'overlay_error' in reports[0]
    else:assert Path(reports[0]['overlay']).is_file()
    assert abs((result['pose'][2]-132+180)%360-180)<5
