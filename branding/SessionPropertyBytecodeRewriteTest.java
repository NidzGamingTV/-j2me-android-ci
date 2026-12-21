package org.microemu.android.asm;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import java.util.ArrayList;
import java.util.List;

import org.junit.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassVisitor;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.MethodVisitor;
import org.objectweb.asm.Opcodes;

public final class SessionPropertyBytecodeRewriteTest {
    private static final String FIXTURE = "org/microemu/android/asm/SessionPropertyFixture";
    private static final String FACADE = "javax/microedition/shell/MidletSystem";

    @Test public void allSystemPropertyApisAreRoutedToWorkerFacade() {
        byte[] transformed = AndroidProducer.instrument(createPropertyFixture(), FIXTURE + ".class");
        List<String> calls = methodCalls(transformed);

        assertTrue(calls.contains(FACADE + "->getProperty(Ljava/lang/String;)Ljava/lang/String;"));
        assertTrue(calls.contains(FACADE + "->getProperty(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;"));
        assertTrue(calls.contains(FACADE + "->setProperty(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;"));
        assertTrue(calls.contains(FACADE + "->clearProperty(Ljava/lang/String;)Ljava/lang/String;"));
        assertTrue(calls.contains(FACADE + "->getProperties()Ljava/util/Properties;"));
        assertTrue(calls.contains(FACADE + "->setProperties(Ljava/util/Properties;)V"));
        assertFalse(calls.stream().anyMatch(call -> call.startsWith("java/lang/System->")
                && (call.contains("Property") || call.contains("Properties"))));
    }

    @Test public void injectedDefaultEncodingLookupUsesWorkerScopedFacade() {
        byte[] transformed = AndroidProducer.instrument(createEncodingFixture(), FIXTURE + ".class");
        List<String> calls = methodCalls(transformed);
        assertTrue(calls.contains(FACADE + "->getProperty(Ljava/lang/String;)Ljava/lang/String;"));
        assertFalse(calls.contains(
                "java/lang/System->getProperty(Ljava/lang/String;)Ljava/lang/String;"));
    }

    private static byte[] createPropertyFixture() {
        ClassWriter writer = new ClassWriter(ClassWriter.COMPUTE_MAXS);
        writer.visit(Opcodes.V1_8, Opcodes.ACC_PUBLIC, FIXTURE, null, "java/lang/Object", null);
        MethodVisitor method = writer.visitMethod(
                Opcodes.ACC_PUBLIC | Opcodes.ACC_STATIC, "exercise", "()V", null, null);
        method.visitCode();
        method.visitLdcInsn("sample.key");
        method.visitMethodInsn(Opcodes.INVOKESTATIC, "java/lang/System", "getProperty",
                "(Ljava/lang/String;)Ljava/lang/String;", false);
        method.visitInsn(Opcodes.POP);
        method.visitLdcInsn("sample.key");
        method.visitLdcInsn("sample.default");
        method.visitMethodInsn(Opcodes.INVOKESTATIC, "java/lang/System", "getProperty",
                "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;", false);
        method.visitInsn(Opcodes.POP);
        method.visitLdcInsn("sample.key");
        method.visitLdcInsn("sample.value");
        method.visitMethodInsn(Opcodes.INVOKESTATIC, "java/lang/System", "setProperty",
                "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;", false);
        method.visitInsn(Opcodes.POP);
        method.visitLdcInsn("sample.key");
        method.visitMethodInsn(Opcodes.INVOKESTATIC, "java/lang/System", "clearProperty",
                "(Ljava/lang/String;)Ljava/lang/String;", false);
        method.visitInsn(Opcodes.POP);
        method.visitMethodInsn(Opcodes.INVOKESTATIC, "java/lang/System", "getProperties",
                "()Ljava/util/Properties;", false);
        method.visitInsn(Opcodes.POP);
        method.visitInsn(Opcodes.ACONST_NULL);
        method.visitMethodInsn(Opcodes.INVOKESTATIC, "java/lang/System", "setProperties",
                "(Ljava/util/Properties;)V", false);
        method.visitInsn(Opcodes.RETURN);
        method.visitMaxs(0, 0);
        method.visitEnd();
        writer.visitEnd();
        return writer.toByteArray();
    }

    private static byte[] createEncodingFixture() {
        ClassWriter writer = new ClassWriter(ClassWriter.COMPUTE_MAXS);
        writer.visit(Opcodes.V1_8, Opcodes.ACC_PUBLIC, FIXTURE, null, "java/lang/Object", null);
        MethodVisitor method = writer.visitMethod(
                Opcodes.ACC_PUBLIC | Opcodes.ACC_STATIC, "encode", "(Ljava/lang/String;)[B", null, null);
        method.visitCode();
        method.visitVarInsn(Opcodes.ALOAD, 0);
        method.visitMethodInsn(Opcodes.INVOKEVIRTUAL, "java/lang/String", "getBytes", "()[B", false);
        method.visitInsn(Opcodes.ARETURN);
        method.visitMaxs(0, 0);
        method.visitEnd();
        writer.visitEnd();
        return writer.toByteArray();
    }

    private static List<String> methodCalls(byte[] classBytes) {
        List<String> calls = new ArrayList<>();
        new ClassReader(classBytes).accept(new ClassVisitor(Opcodes.ASM9) {
            @Override public MethodVisitor visitMethod(
                    int access, String name, String descriptor, String signature, String[] exceptions) {
                return new MethodVisitor(Opcodes.ASM9) {
                    @Override public void visitMethodInsn(
                            int opcode, String owner, String method, String desc, boolean isInterface) {
                        calls.add(owner + "->" + method + desc);
                    }
                };
            }
        }, 0);
        return calls;
    }
}
