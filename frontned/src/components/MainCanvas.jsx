import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Maximize2, Minimize2, ZoomIn, Lock, FileText } from 'lucide-react';
import { Canvas, useLoader } from '@react-three/fiber';
import { OrbitControls, Center, Sky } from '@react-three/drei';
import { STLLoader } from 'three/examples/jsm/loaders/STLLoader';
import * as THREE from 'three';
import './MainCanvas.css';

const StlModel = ({ url }) => {
    const geom = useLoader(STLLoader, url);

    // Rotate geometry so it stands upright and compute its bounding box
    // to position it on top of the ground plane
    const rotatedGeom = React.useMemo(() => {
        const g = geom.clone();
        g.rotateX(-Math.PI / 2);
        g.computeBoundingBox();
        const offsetY = g.boundingBox ? -g.boundingBox.min.y : 0;
        g.translate(0, offsetY, 0);
        return g;
    }, [geom]);

    return (
        <Center disableY>
            <mesh geometry={rotatedGeom}>
                <meshStandardMaterial color="#d4c5a9" roughness={0.6} metalness={0.05} side={THREE.DoubleSide} />
            </mesh>
        </Center>
    );
};

const Ground = () => (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.1, 0]} receiveShadow>
        <planeGeometry args={[2000, 2000]} />
        <meshStandardMaterial color="#4a8c3f" roughness={0.9} />
    </mesh>
);

const MainCanvas = ({ imageData, budgetReport }) => {
    const [showBudget, setShowBudget] = useState(false);
    const [isFullscreen, setIsFullscreen] = useState(false);
    const [coordinates, setCoordinates] = useState({ x: 0, y: 0 });
    const [activeMode, setActiveMode] = useState('2D');
    const [stlUrl, setStlUrl] = useState(null);
    const [isGenerating3D, setIsGenerating3D] = useState(false);

    const handle3DClick = async () => {
        if (activeMode === '3D') return;
        setIsGenerating3D(true);
        try {
            const response = await fetch('http://127.0.0.1:5001/extrude-3d', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ "wall_height": 100.0 })
            });
            if (!response.ok) {
                console.error('Failed to extrude 3D:', await response.text());
                // Fallback to 2D on error if it was a mode switch attempt
                setActiveMode('2D');
            } else {
                const data = await response.json();
                console.log('Successfully extruded 3D:', data);
                if (data.stl_url || data.stlUrl) {
                    setStlUrl(data.stl_url || data.stlUrl);
                    setActiveMode('3D');
                }
            }
        } catch (error) {
            console.error('Error calling /extrude-3d:', error);
            setActiveMode('2D');
        } finally {
            setIsGenerating3D(false);
        }
    };

    const toggleFullscreen = () => {
        setIsFullscreen(!isFullscreen);
    };

    const handleMouseMove = (e) => {
        // Get the bounding rectangle of the relative container
        const rect = e.currentTarget.getBoundingClientRect();

        // Calculate raw position relative to top-left of the container
        const rawX = e.clientX - rect.left;
        const rawY = e.clientY - rect.top;

        // Map it so center of canvas is (0,0) instead of top-left if desired
        // Or leave as raw pixels. We'll do a simple offset for aesthetic purposes.
        const centerX = rect.width / 2;
        const centerY = rect.height / 2;

        const mappedX = rawX - centerX;
        const mappedY = centerY - rawY; // Invert Y axis

        setCoordinates({
            x: mappedX,
            y: mappedY
        });
    };

    return (
        <div className={`main-canvas panel relative ${isFullscreen ? 'fullscreen' : ''}`}>
            <div className="canvas-toolbar">
                <button className="icon-btn" onClick={toggleFullscreen}>
                    {isFullscreen ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
                </button>
                <button className="icon-btn"><ZoomIn size={16} /></button>
            </div>

            <div className="view-modes">
                <button
                    className={`mode-btn ${activeMode === '2D' ? 'active' : ''}`}
                    onClick={() => setActiveMode('2D')}
                >
                    2D
                </button>
                <button
                    className={`mode-btn ${activeMode === '3D' ? 'active' : ''}`}
                    onClick={handle3DClick}
                >
                    3D
                </button>
            </div>

            <div className="canvas-container" onMouseMove={handleMouseMove} style={{ position: 'relative' }}>
                {isGenerating3D && (
                    <div className="loading-overlay" style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, background: 'rgba(0,0,0,0.7)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 10, color: 'white', flexDirection: 'column' }}>
                        <div className="spinner" style={{ border: '4px solid rgba(255,255,255,0.3)', borderTop: '4px solid #fff', borderRadius: '50%', width: '40px', height: '40px', animation: 'spin 1s linear infinite' }} />
                        <h3 style={{ marginTop: '20px', fontFamily: 'Inter, sans-serif', fontWeight: 500 }}>Generating 3D Model...</h3>
                        <p style={{ opacity: 0.8, fontSize: '0.9rem' }}>AutoCAD is computing the extrusion.</p>
                        <style>{`@keyframes spin { 0% { transform: rotate(0deg); } 100% { transform: rotate(360deg); } }`}</style>
                    </div>
                )}
                {activeMode === '3D' && stlUrl ? (
                    <div className="three-canvas-container" style={{ width: '100%', height: '100%' }}>
                        <Canvas camera={{ position: [200, 120, 200], fov: 50, near: 0.1, far: 50000 }}>
                            {/* Sky */}
                            <Sky sunPosition={[100, 50, 100]} />

                            {/* Lighting */}
                            <ambientLight intensity={0.7} />
                            <hemisphereLight
                                color="#b1e1ff"
                                groundColor="#4a8c3f"
                                intensity={0.5}
                            />
                            <directionalLight
                                position={[100, 80, 60]}
                                intensity={1.2}
                                castShadow
                            />

                            {/* Controls — yaw only + pan */}
                            <OrbitControls
                                makeDefault
                                enableZoom={true}
                                enablePan={true}
                                enableRotate={true}
                                enableDamping={true}
                                dampingFactor={0.15}
                                minPolarAngle={Math.PI * 0.1}
                                maxPolarAngle={Math.PI * 0.85}
                                rotateSpeed={0.5}
                                autoRotate={false}
                                target={[0, 0, 0]}
                            />

                            {/* Ground */}
                            <Ground />

                            {/* House model */}
                            <React.Suspense fallback={null}>
                                <StlModel url={`${stlUrl}?t=${Date.now()}`} />
                            </React.Suspense>
                        </Canvas>
                    </div>
                ) : imageData ? (
                    <img src={imageData} alt="Floor Plan" className="floorplan-image" />
                ) : (
                    <div className="grid-overlay"></div>
                )}
            </div>

            <div className="bottom-bar">
                <button className={`budget-btn ${budgetReport ? 'generated' : 'empty'}`} onClick={() => setShowBudget(true)}>
                    {budgetReport ? <FileText size={14} /> : <Lock size={14} />}
                    <span>BUDGET: <span className="budget-amount">{budgetReport ? 'Generated' : '$0'}</span></span>
                </button>

                <div className="coordinates">
                    <div>X: {coordinates.x.toFixed(3)}</div>
                    <div>Y: {coordinates.y.toFixed(3)}</div>
                    <div>Z: 0.000</div>
                </div>
            </div>

            {showBudget && (
                <div className="modal-overlay">
                    <div className="budget-modal">
                        <div className="modal-header">
                            <h3>DETAILED BUDGET BREAKDOWN</h3>
                            <button className="close-btn" onClick={() => setShowBudget(false)}>×</button>
                        </div>

                        <div className="budget-report-content">
                            {budgetReport ? (
                                <ReactMarkdown remarkPlugins={[remarkGfm]}>{budgetReport}</ReactMarkdown>
                            ) : (
                                <div className="empty-budget">
                                    <p>The estimated budget is currently <strong>$0</strong>.</p>
                                    <p className="budget-hint">Submit a construction request to automatically generate a detailed report.</p>
                                </div>
                            )}
                        </div>

                        <button className="close-report" onClick={() => setShowBudget(false)}>
                            CLOSE REPORT
                        </button>
                    </div>
                </div>
            )}
        </div>
    );
};

export default MainCanvas;
